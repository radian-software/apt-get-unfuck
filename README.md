# apt-get unfuck

(Warning: not actually finished. Speculative documentation here. Never
likely to be finished either, because I realized I could just use
BTRFS snapshots instead. And then I realized I could just run Arch,
btw.)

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
* Run `sudo apt-get-unfuck snapshot` to take an initial snapshot,
  debug any errors (see troubleshooting section)

You should now be all set up and all future `apt` commands will
automatically take incremental snapshots of your package
configuration. You may run `apt-get-unfuck history` at any point to
see a log of them, and `sudo apt-get-unfuck rollback` to, well, roll
back to any one of them.

## Uninstall

If you wish to uninstall `apt-get unfuck` you may simply `apt remove
apt-get-unfuck`. This will not remove the saved package database, so
if you reinstall later you can still restore snapshots. If you wish to
free up the disk space, delete `/var/lib/apt-get-unfuck`.

## Implementation & caveats

`apt` makes it frustratingly difficult to make a system configuration
reproducible, so `apt-get unfuck` has to rely on a constellation of
different strategies and heuristics to accomplish its task, most of
which have limitations and drawbacks.

The general idea is that when you take a snapshot, `apt-get unfuck`
produces a list of all the packages you have installed, along with
their versions. Then, it ensures that all those packages are available
as `.deb` files in `/var/lib/apt-get-unfuck/packages`. Finally, it
creates a timestamped snapshot in `/var/lib/apt-get-unfuck/snapshots`.
A snapshot is just a directory containing a bunch of symbolic links to
`.deb` files in `/var/lib/apt-get-unfuck/packages`. (Using symlinks
means we avoid having multiple copies of the same package across
different snapshots.) When you want to restore a snapshot, then,
`apt-get unfuck` can simply compare your currently installed packages
to the ones in the snapshot directory, and use `apt` to reconcile the
differences.

The biggest challenge is: how do we actually get those `.deb` files to
put in `/var/lib/apt-get-unfuck/packages`? Well, `apt-get unfuck` has
a couple of different strategies, in order of preference:

* If `apt-get unfuck` is invoked as part of an APT hook (so,
  automatically) then the hook passes down additional metadata in
  environment variables, which may assist in locating the `.deb` file.
  For example, if you use `apt` to manually install a custom `.deb`
  file, then the hook will tell `apt-get unfuck` about that, so it can
  just copy the `.deb` file directly from where you have it on your
  filesystem.
* The next most preferred strategy is to

...
