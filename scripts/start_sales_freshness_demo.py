"""Run the freshness fix on its own DB/port without touching prior demo servers."""
from start_sales_s2_demo import main

if __name__ == '__main__':
    raise SystemExit(main('freshness'))
