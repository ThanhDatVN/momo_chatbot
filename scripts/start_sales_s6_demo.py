"""Separate S6 local demo; no implicit paid calls or old-server restart."""
from start_sales_s2_demo import main

if __name__ == "__main__": raise SystemExit(main("s6"))
