.PHONY: simulator test wii clean
simulator:
	mkdir -p build
	cc -std=c11 -O2 -Wall -Wextra -Werror tools/simulator.c wii/source/server.c wii/source/sha256.c -o build/hn-simulator
test: simulator
	PYTHONPATH=pc python3 -m unittest discover -s tests -v
wii:
	$(MAKE) -C wii
clean:
	rm -rf build
	$(MAKE) -C wii clean
