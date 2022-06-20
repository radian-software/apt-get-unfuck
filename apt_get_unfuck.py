#!/usr/bin/env python3

import argparse
import dataclasses
import datetime
import os
import pathlib
import re
import shutil
import subprocess
import sys


APT_CACHE_PATH = pathlib.Path("/var/cache/apt/archives")
APT_GET_UNFUCK_CACHE_PATH = pathlib.Path.home() / ".local" / "share" / "apt-get-unfuck"


def log(msg):
    print(msg, file=sys.stderr)


def get_timestamp():
    return datetime.datetime.now().strftime("%Y-%M-%d %H:%M:%S")


@dataclasses.dataclass(frozen=True, order=True)
class Package:
    name: str
    version: str
    arch: str

    def filename(self) -> str:
        return f"{self.name}_{self.version}_{self.arch}.deb"

    def pkgname(self) -> str:
        return f"{self.name}:{self.arch}"

    def constraint(self) -> str:
        return f"{self.name}:{self.arch}={self.version}"


def get_currently_installed_packages() -> list[Package]:
    packages = []
    for line in (
        subprocess.run(["dpkg", "-l"], check=True, stdout=subprocess.PIPE)
        .stdout.decode()
        .splitlines()
    ):
        if line.startswith("ii"):
            _, name, version, arch, *_ = line.split(maxsplit=4)
            name = name.split(":", maxsplit=1)[0]
            packages.append(Package(name, version, arch))
    return sorted(packages)


def list_packages_in_dir(dirname: os.PathLike) -> list[Package]:
    packages = []
    for path in pathlib.Path(dirname).iterdir():
        if not path.name.endswith(".deb"):
            continue
        components = path.name.removesuffix(".deb").split("_")
        if len(components) != 3:
            continue
        packages.append(Package(*components))
    return sorted(packages)


def get_packages_cached_by_apt() -> list[Package]:
    return list_packages_in_dir(APT_CACHE_PATH)


def get_packages_cached_by_apt_get_unfuck() -> list[Package]:
    if not APT_GET_UNFUCK_CACHE_PATH.is_dir():
        return []
    return list_packages_in_dir(APT_GET_UNFUCK_CACHE_PATH)


def get_packages_in_apt_index(relevant_packages) -> list[Package]:
    packages = []
    name = version = arch = from_index = None
    # First pass: get accurate list of which packages were installed
    # from archives and which manually
    log(f"Extracting a lot of information from apt-cache, one moment...")
    for line in (
        subprocess.run(
            ["apt-cache", "dump"],
            check=True,
            stdout=subprocess.PIPE,
        )
        .stdout.decode()
        .splitlines()
    ):
        if not line.startswith(" "):
            if name and version and from_index:
                packages.append(Package(name, version, arch))
            name = version = arch = from_index = None
        if m := re.match(r"^Package: (.+?):(.+)", line):
            name = m.group(1)
            arch = m.group(2)
        elif m := re.match(r"^Package: (.+)", line):
            name = m.group(1)
            arch = "all"  # maybe
        elif m := re.match(r"^ +Version: (.+)", line):
            if version:
                assert name and version and arch
                if from_index:
                    packages.append(Package(name, version, arch))
                version = from_index = None
            version = m.group(1)
        elif m := re.match(r"^ +File: (.+)", line):
            from_index = m.group(1) != "/var/lib/dpkg/status"
    # Second pass: identify correct architectures as apt-cache dump
    # does not include them
    relevant_package_names = set(pkg.name for pkg in relevant_packages)
    ambiguous_packages = set(
        pkg.pkgname()
        for pkg in packages
        if pkg.arch == "all" and pkg.name in relevant_package_names
    )
    name = version = arch = None
    real_architectures = {}
    for line in (
        subprocess.run(
            [
                "apt-cache",
                "show",
                *ambiguous_packages,
            ],
            check=True,
            stdout=subprocess.PIPE,
        )
        .stdout.decode()
        .splitlines()
    ):
        if m := re.match(r"^Package: (.+)", line):
            name = m.group(1)
        elif m := re.match(r"^Version: (.+)", line):
            version = m.group(1)
        elif m := re.match(r"^Architecture: (.+)", line):
            arch = m.group(1)
        elif not line.strip():
            assert name and version and arch
            if arch != "all":
                real_architectures[name, version] = arch
            name = version = arch = None
    packages = [
        Package(
            pkg.name,
            pkg.version,
            pkg.arch if pkg.arch != "all"
            # Maybe need to correct architecture
            else real_architectures.get((pkg.name, pkg.version), pkg.arch),
        )
        for pkg in packages
    ]
    return sorted(packages)


def copy_package_from_apt_cache(package: Package):
    APT_GET_UNFUCK_CACHE_PATH.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(
        APT_CACHE_PATH / package.filename(),
        APT_GET_UNFUCK_CACHE_PATH / package.filename(),
    )


def download_packages(packages: list[Package]):
    try:
        subprocess.run(
            ["apt-get", "download", *(pkg.constraint() for pkg in packages)],
            check=True,
            cwd=APT_GET_UNFUCK_CACHE_PATH,
        )
    except subprocess.CalledProcessError as e:
        # Prevent super long error message from stacktrace
        raise subprocess.CalledProcessError(
            returncode=e.returncode,
            cmd=["apt-get", "download", "... omitted for brevity ..."],
        ) from None


def synthesize_package(package: Package):
    subprocess.run(["dpkg-repack", f"--arch={package.arch}", "--tag=none"], check=True)


def main():
    parser = argparse.ArgumentParser("apt_get_unfuck")
    parser.add_argument(
        "-y", "--yes", action="store_true", help="Execute planned actions"
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="List packages in each group"
    )
    args = parser.parse_args()
    installed_packages = get_currently_installed_packages()
    apt_cached_packages = get_packages_cached_by_apt()
    unfuck_cached_packages = get_packages_cached_by_apt_get_unfuck()
    indexed_packages = get_packages_in_apt_index(installed_packages)
    needed_packages = set(installed_packages) - set(unfuck_cached_packages)
    needed_packages_to_copy = set(needed_packages) & set(apt_cached_packages)
    needed_packages_to_download = (
        set(needed_packages) - set(apt_cached_packages)
    ) & set(indexed_packages)
    needed_packages_to_synthesize = (
        set(needed_packages)
        - set(needed_packages_to_copy)
        - set(needed_packages_to_download)
    )
    if not needed_packages:
        log(
            f"All {len(installed_packages)} installed packages are already cached by apt-get-unfuck, no action needed"
        )
        return
    log(f"Of {len(installed_packages)} installed packages:")
    if unfuck_cached_packages:
        log(f"  - {len(unfuck_cached_packages)} already cached by apt-get-unfuck")
        if args.verbose:
            for pkg in sorted(unfuck_cached_packages):
                log(f"    - {pkg.constraint()}")
    if needed_packages_to_copy:
        log(f"  - {len(needed_packages_to_copy)} to be copied from APT cache")
        if args.verbose:
            for pkg in sorted(needed_packages_to_copy):
                log(f"    - {pkg.constraint()}")
    if needed_packages_to_download:
        log(
            f"  - {len(needed_packages_to_download)} to be downloaded from package archive"
        )
        if args.verbose:
            for pkg in sorted(needed_packages_to_download):
                log(f"    - {pkg.constraint()}")
    if needed_packages_to_synthesize:
        log(
            f"  - {len(needed_packages_to_synthesize)} to be synthesized from live system"
        )
        if args.verbose:
            for pkg in sorted(needed_packages_to_synthesize):
                log(f"    - {pkg.constraint()}")
    if not args.yes:
        return
    for idx, package in enumerate(sorted(needed_packages_to_copy)):
        log(
            f"{get_timestamp()} [{idx+1}/{len(needed_packages_to_copy)}] COPY {package.constraint()}"
        )
        copy_package_from_apt_cache(package)
    if needed_packages_to_download:
        log(
            f"{get_timestamp()} [...] DOWNLOAD {len(needed_packages_to_download)} packages"
        )
        download_packages(sorted(needed_packages_to_download))
    for idx, package in enumerate(sorted(needed_packages_to_synthesize)):
        log(
            f"{get_timestamp()} [{idx+1}/{len(needed_packages_to_synthesize)}] SYNTHESIZE {package.constraint()}"
        )
        synthesize_package(package)


if __name__ == "__main__":
    main()
