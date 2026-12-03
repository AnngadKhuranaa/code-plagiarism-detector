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
    # running totals and counts for every student
    totals = {}
    counts = {}

    for student, subject, mark in records:
        totals[student] = totals.get(student,0)+mark
        counts[student] = counts.get(student,0)+1

    averages = {}
    for student in totals:
        averages[student] = totals[student]/counts[student]   # mean mark
    return averages


def subject_toppers(records):
    # keep the best (student, mark) seen so far for each subject
    best = {}
    for student, subject, mark in records:
        if (subject not in best) or (mark > best[subject][1]):
            best[subject] = (student, mark)
    return best


def letter_grade(average):
    """Convert an average into a letter."""
    if average >= 85:
        return "A"
    elif average >= 70:
        return "B"
    elif average >= 55:
        return "C"
    elif average >= 40:
        return "D"
    else:
        return "F"


def grade_distribution(averages):
    distribution = {"A":0, "B":0, "C":0, "D":0, "F":0}
    for student in averages:
        # count this student's letter
        distribution[letter_grade(averages[student])] += 1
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
