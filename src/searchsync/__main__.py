"""python -m searchsync   (needs Postgres; set DATABASE_URL. Drops and recreates the articles table.)"""
import pandas as pd

from searchsync import experiments as ex

pd.set_option("display.width", 250)
pd.set_option("display.max_colwidth", 80)


def main() -> None:
    print("== relevance on 22 judged queries (480 articles)\n" + ex.relevance().to_string(index=False))
    print("\n== where the tokenizers disagree\n" + ex.stemming_examples().to_string(index=False))
    print("\n== what each sync sees\n" + ex.missed_updates().to_string(index=False))
    print("\n== full rebuild vs incremental, 20,000 articles and 200 edits\n" + ex.sync_cost().to_string(index=False))


if __name__ == "__main__":
    main()
