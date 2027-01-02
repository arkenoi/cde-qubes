# KWin 6.4.4 with three corrections

For a dom0 with Fedora 41's KWin 6.4.4-3.fc41 and qubes' native Wayland windows (Qubes' virtio-gpu preview). Not needed for qubes' ordinary windows.

| Patch | From |
|---|---|
| `nested-commits.patch` | KDE's own correction for [bug 529709](https://bugs.kde.org/show_bug.cgi?id=529709), which the 6.4 series doesn't have: windows that stop being updated |
| `lost-parts.patch` | ours: waiting updates stay in step when a subsurface goes away |
| `frame-painted.patch` | a smaller form of a change in KDE's master |

The patches are under the licences of the KWin files they change (LGPL and GPL, named at the top of each), not under this repository's MIT licence.

## Build
In a Fedora 41 container, never in dom0, about 40 minutes:

```sh
mkdir out && docker run --rm -v "$PWD/dom0/kde/kwin:/k:ro" -v "$PWD/out:/out" fedora:41 bash /k/build.sh /out
```

GitHub's workflow "Corrected KWin" does the same, tests `label-frame` with the result, and keeps the packages for 90 days as the artifact `kwin`. They aren't signed by anyone. `SHA256SUMS` here has the checksums of [run 53280299550](https://github.com/arkenoi/cde-qubes/actions/runs/53280299550);
another build of the same source has other checksums.

## Use
In dom0, as root: `kwin.sh install DIR`, then log in again, which ends all windows. `kwin.sh look` says whether the running KWin is the installed one. `kwin.sh back` brings Fedora's own packages back, also after the next login.
A later KWin from Fedora or Qubes replaces these packages.
