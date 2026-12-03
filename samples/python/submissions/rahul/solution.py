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
    names = []
    sums = []
    counts = []
    for name, subject, mark in records:
        if name not in names:
            names.append(name)
            sums.append(mark)
            counts.append(1)
            continue
        position = names.index(name)
        sums[position] = sums[position] + mark
        counts[position] = counts[position] + 1
    averages = {}
    position = 0
    while position < len(names):
        averages[names[position]] = sums[position] / counts[position]
        position += 1
    return averages


def subject_toppers(records):
    toppers = {}
    index = 0
    while index < len(records):
        name, subject, mark = records[index]
        if subject in toppers and mark <= toppers[subject][1]:
            index += 1
            continue
        toppers[subject] = (name, mark)
        index += 1
    return toppers


def letter_grade(average):
    letter = "F"
    if average >= 40:
        if average >= 85:
            letter = "A"
        elif average >= 70:
            letter = "B"
        elif average >= 55:
            letter = "C"
        else:
            letter = "D"
    return letter


def grade_distribution(averages):
    keys = ["A", "B", "C", "D", "F"]
    counts = [0] * len(keys)
    names = list(averages)
    while names:
        letter = letter_grade(averages[names.pop()])
        counts[keys.index(letter)] += 1
    return dict(zip(keys, counts))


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
