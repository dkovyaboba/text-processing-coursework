#!/usr/bin/env python3
import re
import sys

token_re = re.compile(r"[\w]+", flags=re.UNICODE)
for line in sys.stdin:
    for token in token_re.findall(line):
        print(f"{token.casefold()}\t1")
