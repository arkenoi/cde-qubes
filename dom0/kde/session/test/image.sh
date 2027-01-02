#!/bin/bash
# image.sh OUT: a disk with a dom0 as far as the desktop goes: Fedora 41 with Qubes 4.3's own packages for dom0's desktop, Xfce, lightdm. In OUT: disk.img, vmlinuz, initrd, key.
# Plasma's packages lie ready in it, for the stand-in of qubes-dom0-update. As root in a privileged container of fedora:41.
set -eu ; HERE="$(cd "$(dirname "$0")" && pwd)" ; O=$1 ; M=/mnt/vm ; mkdir -p $M
dnf -q -y install e2fsprogs createrepo_c openssh-clients > /tmp/tools.log 2>&1 || { tail -20 /tmp/tools.log ; exit 1 ; }
cat > /etc/yum.repos.d/q.repo <<'R'
[q]
name=Qubes dom0
baseurl=https://yum.qubes-os.org/r4.3/current/dom0/fc41
# only for this test machine
gpgcheck=0
R
truncate -s 14G "$O/disk.img" ; mkfs.ext4 -q "$O/disk.img" ; mount -o loop "$O/disk.img" $M
D=(dnf -y --installroot=$M --releasever=41 --use-host-config --setopt=install_weak_deps=0 --setopt=keepcache=0)
"${D[@]}" install systemd systemd-udev systemd-networkd systemd-pam kernel-core kernel-modules dracut passwd sudo openssh-server procps-ng iproute findutils diffutils createrepo_c dnf glibc-langpack-en \
    lightdm lightdm-gtk xfce4-session xfwm4 xfce4-panel xfdesktop xfce4-settings xfce4-terminal xfce4-power-manager xfce4-screensaver xfce4-notifyd xfconf Thunar \
    xorg-x11-server-Xorg xorg-x11-drv-libinput xorg-x11-xinit dbus-x11 setxkbmap xrandr xhost xprop xdotool mesa-dri-drivers mesa-libgbm libnotify pipewire wireplumber polkit accountsservice \
    python3-gobject gtk3 python3-qt5 python3-pillow python3-pyxdg python3-xlib python3-pyyaml ImageMagick dejavu-sans-fonts google-noto-sans-fonts zenity \
    qubes-release qubes-desktop-linux-common qubes-core-admin-client qubes-artwork qubes-gui-dom0 qubes-desktop-linux-manager xfce4-settings-qubes qubes-manager > /tmp/base.log 2>&1 || { tail -40 /tmp/base.log ; exit 1 ; }
rpm -r $M -q qubes-desktop-linux-common qubes-gui-dom0 xfwm4 xfce4-session lightdm xfce4-settings-qubes
# Plasma's packages, as qubes-dom0-update would fetch them
"${D[@]}" install --downloadonly --setopt=keepcache=1 --setopt=cachedir=/tmp/plasma kde-settings-qubes qubes-desktop-linux-common-wayland plasma-pa > /tmp/plasma.log 2>&1 || { tail -40 /tmp/plasma.log ; exit 1 ; }
mkdir -p $M/opt/plasma-rpms ; find /tmp/plasma -name '*.rpm' -exec cp {} $M/opt/plasma-rpms/ \; ; echo "Plasma: $(ls $M/opt/plasma-rpms | wc -l) packages, $(du -sh $M/opt/plasma-rpms | cut -f1)"
install -m 755 "$HERE/qubes-dom0-update" $M/usr/local/bin/ ; install -m 755 "$HERE/qubesd.py" $M/usr/local/bin/
mkdir -p $M/var/lib/qubes/updates/rpm ; sed -i 's/^enabled *=.*/enabled=0/' $M/etc/yum.repos.d/*.repo
printf '[qubes-dom0-cached]\nname=Qubes dom0 cached\nbaseurl=file:///var/lib/qubes/updates\ngpgcheck=0\nmetadata_expire=0\nenabled=1\n' > $M/etc/yum.repos.d/qubes-cached.repo
for x in proc dev sys ; do mount --bind /$x $M/$x ; done
cat > $M/etc/systemd/system/test-state.service <<'U'
# how the machine can be reached, on its console
[Service]
Type=oneshot
ExecStart=/bin/bash -c 'sleep 15 ; modprobe -v virtio_net ; ip -br a ; lspci -k ; ss -ltn ; systemctl status -n 15 --no-pager sshd systemd-networkd'
StandardOutput=journal+console
[Install]
WantedBy=multi-user.target
U
chroot $M bash -eu <<'C'
useradd -m -G wheel ark ; echo ark:qubes | chpasswd ; groupadd -f qubes ; gpasswd -a ark qubes >/dev/null
echo 'ark ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/ark
systemctl set-default graphical.target ; systemctl enable lightdm sshd systemd-networkd test-state
echo dom0 > /etc/hostname
C
cat > $M/etc/systemd/system/qubesd-stand-in.service <<'U'
[Service]
ExecStart=/usr/bin/python3 /usr/local/bin/qubesd.py
[Install]
WantedBy=multi-user.target
U
chroot $M systemctl enable qubesd-stand-in
chroot $M systemctl is-enabled lightdm sshd systemd-networkd qubesd-stand-in
printf '[Match]\nName=e*\n[Network]\nDHCP=yes\n' > $M/etc/systemd/network/test.network
echo '/dev/vda / ext4 defaults 0 0' > $M/etc/fstab ; sed -i 's/^SELINUX=.*/SELINUX=disabled/' $M/etc/selinux/config 2>/dev/null || true
for s in qubesd qubes-core qubes-db-dom0 xenstored xenconsoled xen-init-dom0 libvirtd virtxend virtqemud qubes-qmemman ; do chroot $M systemctl mask $s 2>/dev/null || true ; done
ssh-keygen -q -t ed25519 -N '' -f "$O/key" ; install -d -m 700 $M/root/.ssh ; install -m 600 "$O/key.pub" $M/root/.ssh/authorized_keys
V=$(ls $M/lib/modules | head -1) ; echo virtio_net > $M/etc/modules-load.d/test.conf ; ls $M/lib/modules ; find $M/lib/modules -name 'virtio_net*' ; grep -rn 'virtio\|^install' $M/etc/modprobe.d $M/usr/lib/modprobe.d || true
 chroot $M dracut -q --no-hostonly --force --add-drivers "virtio_blk virtio_pci ext4" --force-drivers virtio_net /boot/initrd-test "$V"
cp $M/lib/modules/$V/vmlinuz "$O/vmlinuz" ; cp $M/boot/initrd-test "$O/initrd" ; rm $M/boot/initrd-test
umount $M/proc $M/dev $M/sys ; umount $M ; chmod 644 "$O"/* ; chmod 644 "$O/key" ; ls -la "$O"
