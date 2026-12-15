DEVKITPRO ?= /opt/devkitpro
DEVKITPPC ?= $(DEVKITPRO)/devkitPPC
PYTHON ?= python3
CC := $(DEVKITPPC)/bin/powerpc-eabi-gcc
CFLAGS := -std=gnu11 -O2 -Wall -Wextra -DGEKKO -mrvl -mcpu=750 -meabi -mhard-float -I$(DEVKITPRO)/libogc/include
LDFLAGS := -mrvl -mcpu=750 -meabi -mhard-float -L$(DEVKITPRO)/libogc/lib/wii -lfat -lwiiuse -lbte -logc -lm
SOURCES := source/main.c source/server.c source/sha256.c source/ui.c source/renderer.c source/controls.c
all: boot.dol
source/ui_assets.h: ../assets/logo.png ../assets/fonts/Nunito.ttf ../assets/fonts/OFL.txt ../tools/make_wii_assets.py
	$(PYTHON) ../tools/make_wii_assets.py
hn-connect.elf: $(SOURCES) source/server.h source/sha256.h source/version.h source/ui_assets.h source/controls.h source/renderer.h source/ui.h
	$(CC) $(CFLAGS) $(SOURCES) -o $@ $(LDFLAGS)
boot.dol: hn-connect.elf
	$(DEVKITPRO)/tools/bin/elf2dol $< $@
clean:
	rm -f hn-connect.elf boot.dol source/ui_assets.h
.PHONY: all clean
