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
    per_student = {}
    for who, _, mark in records:
        if who not in per_student:
            per_student[who] = [0, 0]
        per_student[who][0] += mark
        per_student[who][1] += 1
    return {who: pair[0] / pair[1] for who, pair in per_student.items()}


def subject_toppers(records):
    subjects = {subject for _, subject, _ in records}
    toppers = {}
    for subject in subjects:
        entries = [(mark, who) for who, s, mark in records if s == subject]
        mark, who = max(entries)
        toppers[subject] = (who, mark)
    return toppers


def letter_grade(average):
    if average >= 85:
        return "A"
    if average >= 70:
        return "B"
    if average >= 55:
        return "C"
    return "D" if average >= 40 else "F"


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
