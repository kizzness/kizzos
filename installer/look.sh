#!/usr/bin/env bash
# Draws the installer's pictures. look.sh FOLDER, needs rsvg-convert and the font Noto Sans
set -euo pipefail
out=$1/usr/share/anaconda/pixmaps/kizzos; mkdir -p "$out"
defs='<defs><radialGradient id="back" cx=".5" cy=".12" r="1"><stop offset="0" stop-color="#7d1420"/><stop offset=".35" stop-color="#3d0b13"/><stop offset="1" stop-color="#160a0d"/></radialGradient>
<linearGradient id="disc" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e0485a"/><stop offset=".5" stop-color="#cc1f33"/><stop offset="1" stop-color="#9c1424"/></linearGradient></defs>'
# The strip on the left. Tall enough for big screens
rsvg-convert -o "$out/side.png" <<EOF
<svg xmlns="http://www.w3.org/2000/svg" width="204" height="2160" viewBox="0 0 204 2160">$defs
<rect width="204" height="2160" fill="#160a0d"/><rect width="204" height="1000" fill="url(#back)"/>
<path d="M0 470C70 400 130 560 204 440V560C130 650 70 500 0 590Z" fill="#fff" fill-opacity=".07"/>
<path d="M0 520C70 450 130 610 204 490" fill="none" stroke="#fff" stroke-opacity=".28" stroke-width="2"/></svg>
EOF
rsvg-convert -o "$out/top.png" <<EOF
<svg xmlns="http://www.w3.org/2000/svg" width="3840" height="80" viewBox="0 0 3840 80"><rect width="3840" height="80" fill="#2a0d13"/></svg>
EOF
rsvg-convert -o "$out/logo.png" <<EOF
<svg xmlns="http://www.w3.org/2000/svg" width="140" height="140" viewBox="0 0 140 140">$defs
<circle cx="70" cy="48" r="38" fill="url(#disc)" stroke="#fff" stroke-opacity=".5" stroke-width="1.5"/>
<path d="M61 33V63M80 33L62 49L80 63" fill="none" stroke="#fff" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/>
<text x="70" y="122" text-anchor="middle" font-family="Noto Sans" font-size="25" fill="#fff">kizz<tspan font-weight="700">OS</tspan></text></svg>
EOF
