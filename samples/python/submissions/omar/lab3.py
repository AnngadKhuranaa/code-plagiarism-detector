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


CUTOFFS = [(85, "A"), (70, "B"), (55, "C"), (40, "D")]


def student_averages(records):
    grouped = defaultdict(list)
    for learner, _course, score in records:
        grouped[learner].append(score)
    return {learner: mean(scores) for learner, scores in grouped.items()}


def subject_toppers(records):
    leaders = {}
    for learner, course, score in records:
        existing = leaders.get(course)
        if existing is None or score > existing[1]:
            leaders[course] = (learner, score)
    return leaders


def letter_grade(average):
    for limit, grade in CUTOFFS:
        if average >= limit:
            return grade
    return "F"


def grade_distribution(averages):
    tally = defaultdict(int)
    for avg in averages.values():
        tally[letter_grade(avg)] += 1
    return dict(tally)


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
