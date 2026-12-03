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
    names = {r[0] for r in records}
    return {
        n: sum(r[2] for r in records if r[0] == n) / sum(1 for r in records if r[0] == n)
        for n in names
    }


def subject_toppers(records):
    return {
        s: max(((r[0], r[2]) for r in records if r[1] == s), key=lambda p: p[1])
        for s in {r[1] for r in records}
    }


def letter_grade(average):
    return next((g for g, c in (("A", 85), ("B", 70), ("C", 55), ("D", 40)) if average >= c), "F")


def grade_distribution(averages):
    grades = list(map(letter_grade, averages.values()))
    return {g: grades.count(g) for g in "ABCDF"}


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
