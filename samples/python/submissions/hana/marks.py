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
    marks = {}
    for record in records:
        student = record[0]
        if student not in marks:
            marks[student] = []
        marks[student].append(record[2])
    return {student: round(sum(values) / len(values), 2) for student, values in marks.items()}


def subject_toppers(records):
    result = {}
    by_subject = {}
    for student, subject, mark in records:
        by_subject.setdefault(subject, []).append((mark, student))
    for subject, entries in by_subject.items():
        entries.sort(reverse=True)
        top_mark, top_student = entries[0]
        result[subject] = (top_student, top_mark)
    return result


def letter_grade(average):
    if 85 <= average:
        return "A"
    if 70 <= average < 85:
        return "B"
    if 55 <= average < 70:
        return "C"
    if 40 <= average < 55:
        return "D"
    return "F"


def grade_distribution(averages):
    distribution = dict.fromkeys(["A", "B", "C", "D", "F"], 0)
    for average in averages.values():
        distribution[letter_grade(average)] += 1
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
