"""Lab 3 - Marks analyser.

Implement the four functions marked TODO. Do not change load_marks or main.
Input: a CSV file with rows "student,subject,mark".
"""
import csv
import sys
import statistics


def load_marks(path):
    """Provided: return a list of (student, subject, mark) tuples."""
    with open(path, newline="") as handle:
        return [(row[0], row[1], int(row[2])) for row in csv.reader(handle) if row]


def student_averages(records):
    grouped = {}
    for record in records:
        try:
            grouped[record[0]].append(record[2])
        except KeyError:
            grouped[record[0]] = [record[2]]
    return {student: statistics.fmean(values) for student, values in grouped.items()}


def subject_toppers(records):
    winners = {}
    for student, subject, mark in records:
        best = winners.setdefault(subject, (student, mark))
        if mark > best[1]:
            winners[subject] = (student, mark)
    return winners


def letter_grade(average):
    if average >= 70:
        return "A" if average >= 85 else "B"
    if average >= 40:
        return "C" if average >= 55 else "D"
    return "F"


def grade_distribution(averages):
    distribution = {"A": 0, "B": 0, "C": 0, "D": 0, "F": 0}
    for grade in map(letter_grade, averages.values()):
        distribution[grade] += 1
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
