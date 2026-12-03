"""Lab 3 - Marks analyser.

Implement the four functions marked TODO. Do not change load_marks or main.
Input: a CSV file with rows "student,subject,mark".
"""
import csv
import sys
from collections import defaultdict
from statistics import mean


def load_marks(path):
    """Provided: return a list of (student, subject, mark) tuples."""
    with open(path, newline="") as handle:
        return [(row[0], row[1], int(row[2])) for row in csv.reader(handle) if row]


GRADE_BOUNDARIES = [(85, "A"), (70, "B"), (55, "C"), (40, "D")]


def student_averages(records):
    marks_by_student = defaultdict(list)
    for name, _subject, mark in records:
        marks_by_student[name].append(mark)
    return {name: mean(marks) for name, marks in marks_by_student.items()}


def subject_toppers(records):
    toppers = {}
    for name, subject, mark in records:
        current = toppers.get(subject)
        if current is None or mark > current[1]:
            toppers[subject] = (name, mark)
    return toppers


def letter_grade(average):
    for boundary, letter in GRADE_BOUNDARIES:
        if average >= boundary:
            return letter
    return "F"


def grade_distribution(averages):
    counts = defaultdict(int)
    for value in averages.values():
        counts[letter_grade(value)] += 1
    return dict(counts)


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
