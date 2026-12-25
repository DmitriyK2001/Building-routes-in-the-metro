"""Estimate the train change between Filyovskaya services at Kyivskaya.

The daytime headways for trains towards Kuntsevskaya and Moscow-City are
reported as 5 and 14 minutes respectively (WikiRoutes, July 2026):
https://ru.wikiroutes.info/msk?routes=6536

Assume uniform arrivals relative to each departure schedule. The expected
wait is half the destination service's headway. Average the two directions
for the current undirected graph; the shared island platform needs no
separate corridor or escalator allowance.
"""

import csv
import json
import estimate_line5_times as geo


WORK = geo.WORK
KEY = 'Киевская (4):Киевская (4А)'
DAYTIME_HEADWAY_MINUTES = (5, 14)


def main():
    # Average of the two directional expected waits, in seconds.
    estimated = round(sum(DAYTIME_HEADWAY_MINUTES) / 4 * 60)
    reference = geo.reference_weights()
    output = WORK / 'weights.line5-estimated.json'
    candidate = geo.experimental_weights()
    baseline = round(reference[KEY] * 60)
    error = estimated - baseline
    report = dict(segment=KEY, reference_seconds=baseline, estimate_seconds=estimated,
                  error_seconds=error, absolute_error_percent=round(abs(error) / baseline * 100, 2))
    candidate[KEY] = estimated / 60
    output.write_text(json.dumps(candidate, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    with (WORK / 'branch-change-comparison.csv').open('w', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=report.keys())
        writer.writeheader()
        writer.writerow(report)
    print(report)


if __name__ == '__main__':
    main()
