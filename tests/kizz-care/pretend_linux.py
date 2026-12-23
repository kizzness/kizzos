"""Stands in for the parts of Linux's os module that Windows doesn't have, so kizz-care's tests also run there.

Opened folders are kept as paths, and links are Windows folder links. It follows the Linux rules that matter here: a link is
refused by O_NOFOLLOW, and an opened folder stays the same folder when it is moved. On Linux the tests use the real thing.
"""
import _winapi, errno, itertools, os, re, shutil, stat, types

O_DIRECTORY, O_NOFOLLOW = 0x10000, 0x20000  # the stand-in values kizz-care uses without the real ones


class PretendLinux:
    def __init__(self):
        self.opened, self.numbers = {}, itertools.count(100000)
        self.owners, self.drives, self.modes, self.stuck = {}, {}, {}, set()  # by path

    def __getattr__(self, name):
        return getattr(os, name)

    def geteuid(self):
        return 1000

    def full(self, name, at=None):
        m = re.fullmatch(r"/proc/self/fd/(\d+)", str(name))
        if m:
            return self.opened[int(m[1])]
        return os.path.join(self.opened[at], name) if at is not None else str(name)

    def stat_path(self, path):
        st = os.lstat(path)
        link = os.path.isjunction(path) or os.path.islink(path)
        folder = stat.S_ISDIR(st.st_mode) and not link
        mode = (stat.S_IFLNK | 0o777) if link else (st.st_mode & ~0o777) | self.modes.get(path, 0o700 if folder else 0o600)
        return types.SimpleNamespace(st_mode=mode, st_ino=st.st_ino, st_dev=self.drives.get(path, st.st_dev), st_uid=self.owners.get(path, 1000),
                                     st_nlink=st.st_nlink, st_size=st.st_size, st_blocks=-(-st.st_size // 512), st_mtime=st.st_mtime, st_ctime=st.st_mtime)

    def open(self, name, flags, mode=0o777, *, dir_fd=None):
        path = self.full(name, dir_fd)
        if flags & (O_DIRECTORY | O_NOFOLLOW) and os.path.lexists(path):
            kind = self.stat_path(path).st_mode
            if stat.S_ISLNK(kind):
                if flags & O_NOFOLLOW:
                    raise OSError(errno.ELOOP, "a link", name)
                path = os.path.realpath(path)
                kind = self.stat_path(path).st_mode
            if flags & O_DIRECTORY and not stat.S_ISDIR(kind):
                raise NotADirectoryError(errno.ENOTDIR, "not a folder", name)
        if flags & O_DIRECTORY or os.path.isdir(path):
            if not os.path.lexists(path):
                raise FileNotFoundError(errno.ENOENT, "missing", name)
            fd = next(self.numbers)
            self.opened[fd] = path
            return fd
        return os.open(path, (flags & ~(O_DIRECTORY | O_NOFOLLOW)) | os.O_BINARY, mode)

    def close(self, fd):
        if fd in self.opened:
            del self.opened[fd]
        else:
            os.close(fd)

    def fstat(self, fd):
        return self.stat_path(self.opened[fd]) if fd in self.opened else os.fstat(fd)

    def stat(self, name, *, dir_fd=None, follow_symlinks=True):
        path = self.full(name, dir_fd)
        return self.stat_path(os.path.realpath(path) if follow_symlinks else path)

    def listdir(self, where):
        return os.listdir(self.opened.get(where, where) if isinstance(where, int) else where)

    def readlink(self, name):
        return self.full(name)

    def chmod(self, name, mode):
        self.modes[self.full(name)] = mode

    def parent_ok(self, path):
        if path in self.stuck or self.modes.get(os.path.dirname(path), 0o700) & 0o300 != 0o300:
            raise PermissionError(errno.EACCES, "not allowed", path)

    def unlink(self, name, *, dir_fd=None):
        path = self.full(name, dir_fd)
        self.parent_ok(path)
        if stat.S_ISLNK(self.stat_path(path).st_mode):
            return os.rmdir(path) if os.path.isjunction(path) else os.unlink(path)
        if os.path.isdir(path):
            raise IsADirectoryError(errno.EISDIR, "a folder", path)
        os.unlink(path)

    def rmdir(self, name, *, dir_fd=None):
        path = self.full(name, dir_fd)
        self.parent_ok(path)
        if os.path.isjunction(path):
            raise NotADirectoryError(errno.ENOTDIR, "a link", path)
        os.rmdir(path)

    def mkdir(self, name, mode=0o777, *, dir_fd=None):
        os.mkdir(self.full(name, dir_fd))

    def rename(self, old, new, *, src_dir_fd=None, dst_dir_fd=None):
        old, new = self.full(old, src_dir_fd), self.full(new, dst_dir_fd)
        if self.modes.get(old, 0o700) & 0o200 == 0:
            raise PermissionError(errno.EACCES, "a read only folder can't change its parent", old)
        os.replace(old, new)
        self.moved(old, new)

    def moved(self, old, new):
        def follow(path):
            return new + path[len(old):] if path == old or path.startswith(old + os.sep) else path
        self.opened = {fd: follow(p) for fd, p in self.opened.items()}
        for table in ("owners", "drives", "modes"):
            setattr(self, table, {follow(p): v for p, v in getattr(self, table).items()})
        self.stuck = {follow(p) for p in self.stuck}

    def statvfs(self, path):
        total, _, free = shutil.disk_usage(path)
        return types.SimpleNamespace(f_bavail=free, f_blocks=total, f_frsize=1)

    @staticmethod
    def link(target, name):
        if not os.path.isdir(target):
            raise NotImplementedError  # links to files need special rights on Windows
        _winapi.CreateJunction(str(target), str(name))
