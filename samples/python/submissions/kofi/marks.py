"""Lab 3 - Marks analyser.

Implement the four functions marked TODO. Do not change load_marks or main.
Input: a CSV file with rows "student,subject,mark".
"""
import csv
import sys


def load_marks(path):
    """Provided: return a list of (student, subject, mark) tuples."""
    with open(path, newline="") as handle:
        return [(row[0], row[1], int(row[2])) for row in csv.reader(handle) if row]


def student_averages(records):
    table = {}
    for student, subject, mark in records:
        table.setdefault(student, {})[subject] = mark
    averages = {}
    for student, subjects in table.items():
        total = 0
        for mark in subjects.values():
            total = total + mark
        averages[student] = total / len(subjects)
    return averages


def subject_toppers(records):
    table = {}
    for student, subject, mark in records:
        table.setdefault(subject, {})[student] = mark
    toppers = {}
    for subject, marks in table.items():
        winner = max(marks, key=marks.get)
        toppers[subject] = (winner, marks[winner])
    return toppers


def letter_grade(average):
    grades = ["F", "D", "C", "B", "A"]
    limits = [40, 55, 70, 85]
    level = 0
    for limit in limits:
        if average >= limit:
            level += 1
    return grades[level]


def grade_distribution(averages):
    distribution = {}
    for grade in "ABCDF":
        distribution[grade] = len([a for a in averages.values() if letter_grade(a) == grade])
    return distribution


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
