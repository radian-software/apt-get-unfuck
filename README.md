# apt-get unfuck

Did you ever fuck up your system with `apt-get` and wish you could
just run `apt-get unfuck` and have everything go back to working? Well
then this is the tool for you.

`apt-get unfuck` implements a robust checkpoint/restore mechanism on
top of APT, which makes it possible to roll back your system
configuration to any point in the past, even if the old versions of
packages cannot be downloaded any more (as is often the case, even if
they are only a week old - thanks Ubuntu).

## Quick start

The "no-brainer" setup is as follows:

* Run a full system upgrade - not required, but will probably speed up
  the initial snapshot (read on for details about why)
* Download & install the `apt-get unfuck` Debian package from the
  GitHub Releases on this repo
* Run `apt-get-unfuck snapshot` to take an initial snapshot, debug any
  errors (see troubleshooting section)

You should now be all set up and all future `apt` commands will
automatically take incremental snapshots of your package
configuration. You may run `apt-get-unfuck history` at any point to
see a log of them, and `sudo apt-get-unfuck rollback` to, well, roll
back to any one of them.

## Uninstall

If you wish to uninstall `apt-get-unfuck` you may simply `apt remove
apt-get-unfuck`. This will not remove the saved package database, so
if you reinstall later you can still restore snapshots. If you wish to
free up the disk space, delete `~/.local/share/apt-get-unfuck`.

## Implementation & caveats

...
