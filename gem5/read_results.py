import csv
rows = list(csv.DictReader(open('/mnt/c/Users/omdag/OneDrive/Desktop/Xsc/gem5/results/xsc_perf.csv')))
for r in rows:
    print(r)
