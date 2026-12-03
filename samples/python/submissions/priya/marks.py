"""Lab 3 - Marks analyser.

Implement the four functions marked TODO. Do not change load_marks or main.
Input: a CSV file with rows "student,subject,mark".
"""
import csv
import sys
from operator import itemgetter
from itertools import groupby


def load_marks(path):
    """Provided: return a list of (student, subject, mark) tuples."""
    with open(path, newline="") as handle:
        return [(row[0], row[1], int(row[2])) for row in csv.reader(handle) if row]


def letter_grade(average):
    if average < 40:
        return "F"
    if average < 55:
        return "D"
    if average < 70:
        return "C"
    if average < 85:
        return "B"
    return "A"


def grade_distribution(averages):
    letters = [letter_grade(a) for a in averages.values()]
    return {letter: letters.count(letter) for letter in "ABCDF"}


def subject_toppers(records):
    toppers = {}
    ordered = sorted(records, key=lambda r: (r[1], -r[2], r[0]))
    for subject, group in groupby(ordered, key=itemgetter(1)):
        name, _, mark = next(group)
        toppers[subject] = (name, mark)
    return toppers


def student_averages(records):
    result = {}
    ordered = sorted(records, key=itemgetter(0))
    for name, group in groupby(ordered, key=itemgetter(0)):
        marks = [mark for _, _, mark in group]
        result[name] = sum(marks) / len(marks)
    return result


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
