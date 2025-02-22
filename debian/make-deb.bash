#!/usr/bin/env bash

set -euxo pipefail
cd "$(dirname "$0")"

if [[ -z "${VERSION:-}" ]]; then
    VERSION="$(git describe --tags --dirty | sed 's/^v//')"
fi

rm -rf tmp

mkdir -p tmp/pkg/usr/bin
cp -T ../apt_get_unfuck.py tmp/pkg/usr/bin/apt-get-unfuck

mkdir -p tmp/pkg/apt.conf.d
tee tmp/pkg/apt.conf.d/99-apt-get-unfuck <<EOF >/dev/null

EOF

mkdir -p tmp/pkg/DEBIAN
tee tmp/pkg/DEBIAN/control <<EOF >/dev/null
Package: apt-get-unfuck
Version: ${VERSION}
Section: admin
Priority: optional
Architecture: all
Maintainer: Radian LLC <contact+apt-get-unfuck@radian.codes>
Description: Automatically checkpoint and restore installed Debian packages
Depends: python3, apt, dpkg-repack
EOF

mkdir -p "out/${VERSION}"
fakeroot dpkg-deb --build tmp/pkg "out/${VERSION}/apt-get-unfuck-${VERSION}.deb"

if (("$#" >= 1)) && [[ "$1" =~ -i|--install ]]; then
    sudo apt reinstall "./out/${VERSION}/apt-get-unfuck-${VERSION}.deb"
fi
