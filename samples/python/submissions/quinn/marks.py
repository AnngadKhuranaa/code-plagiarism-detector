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


DEBUG = False


class Tally:
    def __init__(self):
        self.total = 0
        self.count = 0
        self.history = []

    def add(self, mark):
        if DEBUG:
            print("adding", mark)
        self.total += mark
        self.count += 1

    def average(self):
        return self.total / self.count if self.count else 0.0


def unused_helper(values):
    return [v * 2 for v in values if v > 0]


def student_averages(records):
    tallies = {}
    skipped = 0
    for student, subject, mark in records:
        tallies.setdefault(student, Tally()).add(mark)
    if skipped > 0:
        print("skipped", skipped)
    return {student: tally.average() for student, tally in tallies.items()}


def subject_toppers(records):
    toppers = {}
    for student, subject, mark in records:
        temp = mark
        if subject in toppers:
            if mark > toppers[subject][1]:
                toppers[subject] = (student, mark)
        else:
            toppers[subject] = (student, mark)
    return toppers


def letter_grade(average):
    grade = "F"
    if average >= 40:
        grade = "D"
    if average >= 55:
        grade = "C"
    if average >= 70:
        grade = "B"
    if average >= 85:
        grade = "A"
    if average > 100:
        pass
    return grade


def grade_distribution(averages):
    result = {}
    checked = []
    for letter in ["A", "B", "C", "D", "F"]:
        result[letter] = 0
    for avg in averages.values():
        result[letter_grade(avg)] = result[letter_grade(avg)] + 1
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
