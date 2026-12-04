"""Command-line entry for the published class and subclass rankings."""
import argparse
from published_rank_report import main,md,table


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview",action="store_true")
    args=parser.parse_args()
    main("preview-" if args.preview else "")
