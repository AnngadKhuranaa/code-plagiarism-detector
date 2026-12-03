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
    i = 0
    while i < len(records):
        name, subject, mark = records[i]
        if name in names:
            position = names.index(name)
            sums[position] += mark
            counts[position] += 1
        else:
            names.append(name)
            sums.append(mark)
            counts.append(1)
        i += 1
    averages = {}
    for position in range(len(names)):
        averages[names[position]] = sums[position] / counts[position]
    return averages


def subject_toppers(records):
    toppers = {}
    for index in range(len(records)):
        name, subject, mark = records[index]
        if subject not in toppers:
            toppers[subject] = (name, mark)
        elif mark > toppers[subject][1]:
            toppers[subject] = (name, mark)
    return toppers


def letter_grade(average):
    if average >= 85:
        letter = "A"
    elif average >= 70:
        letter = "B"
    elif average >= 55:
        letter = "C"
    elif average >= 40:
        letter = "D"
    else:
        letter = "F"
    return letter


def grade_distribution(averages):
    keys = ["A", "B", "C", "D", "F"]
    counts = [0, 0, 0, 0, 0]
    for name in averages:
        letter = letter_grade(averages[name])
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
