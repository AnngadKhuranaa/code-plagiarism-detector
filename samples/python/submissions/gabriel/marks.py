"""Lab 3 - Marks analyser.

Implement the four functions marked TODO. Do not change load_marks or main.
Input: a CSV file with rows "student,subject,mark".
"""
import csv
import sys
import bisect
from functools import reduce


def load_marks(path):
    """Provided: return a list of (student, subject, mark) tuples."""
    with open(path, newline="") as handle:
        return [(row[0], row[1], int(row[2])) for row in csv.reader(handle) if row]


def student_averages(records):
    def combine(acc, record):
        name, _, mark = record
        total, count = acc.get(name, (0, 0))
        acc[name] = (total + mark, count + 1)
        return acc

    sums = reduce(combine, records, {})
    return {name: total / count for name, (total, count) in sums.items()}


def subject_toppers(records):
    def better(current, record):
        name, subject, mark = record
        if subject not in current or current[subject][1] < mark:
            current[subject] = (name, mark)
        return current

    return reduce(better, records, {})


def letter_grade(average):
    return "FDCBA"[bisect.bisect_right([40, 55, 70, 85], average)]


def grade_distribution(averages):
    start = dict.fromkeys("ABCDF", 0)
    return reduce(
        lambda acc, avg: {**acc, letter_grade(avg): acc[letter_grade(avg)] + 1},
        averages.values(),
        start,
    )


def main():
    records = load_marks(sys.argv[1])
    averages = student_averages(records)
    for student in sorted(averages):
        average = averages[student]
        print(f"{student:<12} {average:6.2f}  {letter_grade(average)}")
    for subject, (student, mark) in sorted(subject_toppers(records).items()):
        print(f"Top in {subject}: {student} ({mark})")
    print("Distribution:", grade_distribution(averages))


if __name__ == "__main__":
    main()
