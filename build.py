"""Build all files using the checked-in rate snapshot."""

from analysis import build
from preview import preview
from workbook import workbook

if __name__ == "__main__":
    build()
    preview()
    workbook()
