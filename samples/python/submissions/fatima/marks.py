"""Lab 3 - Marks analyser.

Implement the four functions marked TODO. Do not change load_marks or main.
Input: a CSV file with rows "student,subject,mark".
"""
import csv
import sys
from collections import Counter


def load_marks(path):
    """Provided: return a list of (student, subject, mark) tuples."""
    with open(path, newline="") as handle:
        return [(row[0], row[1], int(row[2])) for row in csv.reader(handle) if row]


def student_averages(records):
    total = Counter()
    seen = Counter()
    for who, _, mark in records:
        total[who] += mark
        seen[who] += 1
    return {who: total[who] / seen[who] for who in total}


def subject_toppers(records):
    subjects = {subject for _, subject, _ in records}
    toppers = {}
    for subject in subjects:
        entries = [(mark, who) for who, s, mark in records if s == subject]
        mark, who = max(entries)
        toppers[subject] = (who, mark)
    return toppers


def letter_grade(average):
    cutoffs = {"A": 85, "B": 70, "C": 55, "D": 40}
    for letter, cutoff in cutoffs.items():
        if average >= cutoff:
            return letter
    return "F"


def grade_distribution(averages):
    tally = Counter(letter_grade(value) for value in averages.values())
    return {letter: tally.get(letter, 0) for letter in "ABCDF"}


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
