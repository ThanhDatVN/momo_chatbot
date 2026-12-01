"""Separate S4 server and database; never stop prior milestone/user servers."""
from start_sales_s2_demo import main

if __name__ == '__main__': raise SystemExit(main('s4'))
