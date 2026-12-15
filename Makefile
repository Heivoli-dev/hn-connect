.PHONY: simulator test wii clean
simulator:
	mkdir -p build
	cc -std=c11 -O2 -Wall -Wextra -Werror tools/simulator.c wii/source/server.c wii/source/sha256.c -o build/hn-simulator
test: simulator
	cc -std=c11 -O2 -Wall -Wextra -Werror tests/test_wii_controls.c wii/source/controls.c -lm -o build/hn-controls-test
	./build/hn-controls-test
	PYTHONPATH=pc python3 -m unittest discover -s tests -v
	cc -std=c11 -O2 -Wall -Wextra -Werror -D_POSIX_C_SOURCE=200809L -include tests/wii_socket_contract.h tools/simulator.c wii/source/server.c wii/source/sha256.c -o build/hn-wii-contract
	HN_SIMULATOR=$(CURDIR)/build/hn-wii-contract PYTHONPATH=pc python3 -m unittest discover -s tests -v
wii:
	$(MAKE) -C wii
clean:
	rm -rf build
	$(MAKE) -C wii clean
