# Gets what SPO/OGE needs. .gitmodules has the paths and the addresses.

# Where a copy without git gets its own commit from.
ORIGIN ?= https://github.com/StalePixels/SPOOGE.git

SUBMODULES := $(shell git config -f .gitmodules --get-regexp '^submodule\..*\.path$$' | awk '{ print $$2 }')

.PHONY: all
all: $(addsuffix /.git,$(SUBMODULES))

# A zip of the repository has .gitmodules, but not the commits of the
# submodules. git archive writes the zip's own commit in .zip-commit, so such a
# folder becomes a clone first. The other files in it stay as they are.
%/.git:
	@if ! test -e .git || ! git rev-parse -q --verify HEAD > /dev/null; then \
		commit=$$(cat .zip-commit); \
		case "$$commit" in \
		*[!0-9a-f]*|'') echo "This folder is not a clone, and .zip-commit has no commit. Clone $(ORIGIN)" >&2; exit 1;; \
		esac; \
		set -e; \
		git init -q; \
		git remote get-url origin > /dev/null 2>&1 || git remote add origin "$(ORIGIN)"; \
		git fetch -q --depth 1 origin "$$commit"; \
		git reset -q --mixed "$$commit"; \
		git checkout -q -- .zip-commit; \
	fi
	git submodule update --init $*
