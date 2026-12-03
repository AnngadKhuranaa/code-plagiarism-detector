"""Lab 3 - Marks analyser.

Implement the four functions marked TODO. Do not change load_marks or main.
Input: a CSV file with rows "student,subject,mark".
"""
import csv
import sys
from dataclasses import dataclass, field


def load_marks(path):
    """Provided: return a list of (student, subject, mark) tuples."""
    with open(path, newline="") as handle:
        return [(row[0], row[1], int(row[2])) for row in csv.reader(handle) if row]


@dataclass
class StudentRecord:
    marks: list = field(default_factory=list)

    @property
    def average(self):
        return sum(self.marks) / len(self.marks)


def student_averages(records):
    students = {}
    for name, _subject, mark in records:
        students.setdefault(name, StudentRecord()).marks.append(mark)
    return {name: record.average for name, record in students.items()}


def subject_toppers(records):
    best_mark = {}
    best_student = {}
    for name, subject, mark in records:
        if mark > best_mark.get(subject, -1):
            best_mark[subject] = mark
            best_student[subject] = name
    return {subject: (best_student[subject], best_mark[subject]) for subject in best_mark}


def letter_grade(average):
    match int(average // 5):
        case 17 | 18 | 19 | 20:
            return "A"
        case 14 | 15 | 16:
            return "B"
        case 11 | 12 | 13:
            return "C"
        case 8 | 9 | 10:
            return "D"
        case _:
            return "F"


def grade_distribution(averages):
    letters = sorted(letter_grade(a) for a in averages.values())
    return {letter: sum(1 for x in letters if x == letter) for letter in "ABCDF"}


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
