PREFIX ?= /usr
DESTDIR ?=
LIB = $(PREFIX)/share/hypermouse
UDEVDIR ?= $(PREFIX)/lib/udev/rules.d
UNITDIR ?= $(PREFIX)/lib/systemd/user

install:
	install -Dm755 bin/hypermouse $(DESTDIR)$(PREFIX)/bin/hypermouse
	sed -i 's|/usr/share/hypermouse|$(LIB)|' $(DESTDIR)$(PREFIX)/bin/hypermouse
	install -Dm644 src/hm_common.py $(DESTDIR)$(LIB)/hm_common.py
	install -Dm644 src/hm_i18n.py $(DESTDIR)$(LIB)/hm_i18n.py
	install -Dm644 -t $(DESTDIR)$(LIB)/locale src/locale/*.txt
	install -Dm755 src/hypermouse.py $(DESTDIR)$(LIB)/hypermouse.py
	install -Dm755 src/hm-daemon.py $(DESTDIR)$(LIB)/hm-daemon.py
	install -Dm755 src/hm-tray.py $(DESTDIR)$(LIB)/hm-tray.py
	install -Dm755 src/hm-turbo.py $(DESTDIR)$(LIB)/hm-turbo.py
	install -Dm644 data/io.github.dazfasta.Hypermouse.desktop $(DESTDIR)$(PREFIX)/share/applications/io.github.dazfasta.Hypermouse.desktop
	install -Dm644 data/io.github.dazfasta.Hypermouse.svg $(DESTDIR)$(PREFIX)/share/icons/hicolor/scalable/apps/io.github.dazfasta.Hypermouse.svg
	install -dm755 $(DESTDIR)$(UNITDIR)
	sed 's|@LIB@|$(LIB)|' data/hypermouse.service > $(DESTDIR)$(UNITDIR)/hypermouse.service
	sed 's|@LIB@|$(LIB)|' data/hypermouse-tray.service > $(DESTDIR)$(UNITDIR)/hypermouse-tray.service
	install -Dm644 data/70-hypermouse.rules $(DESTDIR)$(UDEVDIR)/70-hypermouse.rules
	install -Dm644 LICENSE $(DESTDIR)$(PREFIX)/share/licenses/hypermouse/LICENSE

uninstall:
	rm -rf $(DESTDIR)$(LIB)
	rm -f $(DESTDIR)$(PREFIX)/bin/hypermouse \
	      $(DESTDIR)$(PREFIX)/share/applications/io.github.dazfasta.Hypermouse.desktop \
	      $(DESTDIR)$(PREFIX)/share/icons/hicolor/scalable/apps/io.github.dazfasta.Hypermouse.svg \
	      $(DESTDIR)$(UNITDIR)/hypermouse.service \
	      $(DESTDIR)$(UNITDIR)/hypermouse-tray.service \
	      $(DESTDIR)$(UDEVDIR)/70-hypermouse.rules
	rm -rf $(DESTDIR)$(PREFIX)/share/licenses/hypermouse

.PHONY: install uninstall
