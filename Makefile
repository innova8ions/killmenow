CC ?= cc
CFLAGS ?= -O2
LDLIBS += -lcrypto

.PHONY: all check clean
all: helper

helper: helper.c
	$(CC) $(CPPFLAGS) $(CFLAGS) -std=c17 -Wall -Wextra -Werror -fstack-protector-strong $(LDFLAGS) -o $@ $< $(LDLIBS)

check: helper
	bash -n module-setup.sh
	for file in boot-unlock pam-check trigger; do dash -n "$$file" || exit; done
	python3 tests/check.py

clean:
	rm -f helper
