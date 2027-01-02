.PHONY: tree test icon install build clean

tree:
	python3 scripts/make_tree.py

test:
	python3 -m py_compile src/sunlit_bitmap/sbm.py src/sunlit_bitmap/sbm2png.py
	python3 src/sunlit_bitmap/sbm.py --info icon/icon.sbm
	bash -n install/install.sh
	node --check web/sbm.js

icon:
	python3 src/sunlit_bitmap/sbm.py --make icon/icon.txt

install:
	bash install/install.sh

build:
	python3 -m build

clean:
	rm -rf dist build *.egg-info src/*.egg-info
