# Read by the installer only while a person is using it. Nothing about drives may ever stand here: the person chooses
ostreecontainer --transport=registry --url=ghcr.io/kizzness/kizzos:testing --no-signature-verification
# Otherwise it looks for a login screen, doesn't find ours, and kizzOS starts with a text login
xconfig --startxonboot
