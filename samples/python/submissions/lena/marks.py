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
    result = {}
    for name in sorted({name for name, _, _ in records}):
        own = [mark for who, _, mark in records if who == name]
        result[name] = sum(own) / len(own)
    return result


def subject_toppers(records):
    toppers = {}
    for name, subject, mark in sorted(records, key=lambda item: item[2]):
        toppers[subject] = (name, mark)  # later (higher) marks overwrite earlier ones
    return toppers


def letter_grade(average):
    table = [("A", 85), ("B", 70), ("C", 55), ("D", 40), ("F", 0)]
    return [letter for letter, low in table if average >= low][0]


def grade_distribution(averages):
    distribution = {letter: 0 for letter in "ABCDF"}
    for name, avg in averages.items():
        grade = letter_grade(avg)
        distribution[grade] = distribution[grade] + 1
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
