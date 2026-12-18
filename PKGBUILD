# Maintainer: Dazfasta <369660968+Dazfasta@users.noreply.github.com>
pkgname=hypermouse
pkgver=1.1.7
pkgrel=1
pkgdesc="Custom mouse buttons per program: keys, macros, turbo, hypershift and scripts (GTK4, powered by xremap)"
arch=('any')
url="https://github.com/Dazfasta/hypermouse"
license=('GPL-3.0-or-later')
depends=('python' 'python-gobject' 'gtk4' 'libadwaita' 'gtk3' 'python-evdev' 'python-yaml' 'libnotify' 'xremap')
optdepends=('libayatana-appindicator: tray icon'
            'gnome-shell-extension-appindicator: tray icon on GNOME'
            'kdotool: list open windows on KDE Plasma'
            'xorg-xprop: list open windows on X11'
            'python-openrazer: DPI per profile on Razer mice'
            'libratbag: DPI per profile on Logitech and other mice')
install=hypermouse.install
source=("$pkgname-$pkgver.tar.gz::$url/archive/v$pkgver.tar.gz")
sha256sums=('SKIP')

package() {
  cd "$pkgname-$pkgver"
  make DESTDIR="$pkgdir" PREFIX=/usr install
}
