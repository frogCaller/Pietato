# Housewalk - needs arm-none-eabi-gcc (apt install gcc-arm-none-eabi), python3 and node
CC      = arm-none-eabi-gcc
OBJCOPY = arm-none-eabi-objcopy
CFLAGS  = -mcpu=arm7tdmi -mthumb -mthumb-interwork -O2 -Wall -ffreestanding -fno-strict-aliasing
LDFLAGS = -mcpu=arm7tdmi -mthumb-interwork -nostartfiles -nostdlib -T gba.ld
LAYOUT ?= layouts/default.json

all: housewalk.gba editor.html

# the game with a house built in
housewalk.gba: build/code.gba $(LAYOUT) tools/house.js
	node tools/house.js build $(LAYOUT) build/code.gba $@

# the editor page carries the game code so it can write ROMs by itself
editor.html: editor/editor.src.html tools/house.js tools/make_editor.js build/code.gba layouts/default.json
	node tools/make_editor.js

build/code.gba: build/code.elf
	$(OBJCOPY) -O binary $< $@
	python3 tools/gbafix.py $@

build/code.elf: build/crt0.o build/main.o build/assets.o
	$(CC) $(LDFLAGS) $^ -lgcc -o $@

build/%.o: src/%.c src/gba.h src/assets.h | build
	$(CC) $(CFLAGS) -c $< -o $@

build/crt0.o: src/crt0.s | build
	$(CC) -mcpu=arm7tdmi -c $< -o $@

build:
	mkdir -p build

assets:
	python3 tools/make_assets.py

clean:
	rm -rf build housewalk.gba editor.html

.PHONY: all assets clean
