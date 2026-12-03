"""Lab 3 - Marks analyser.

Implement the four functions marked TODO. Do not change load_marks or main.
Input: a CSV file with rows "student,subject,mark".
"""
import csv
import sys
from functools import reduce
import bisect


def load_marks(path):
    """Provided: return a list of (student, subject, mark) tuples."""
    with open(path, newline="") as handle:
        return [(row[0], row[1], int(row[2])) for row in csv.reader(handle) if row]


def letter_grade(average):
    # binary search over the grade boundaries
    return "FDCBA"[bisect.bisect_right([40, 55, 70, 85], average)]


def subject_toppers(records):
    def keep_best(best, row):
        who, course, score = row
        if course not in best or best[course][1] < score:
            best[course] = (who, score)
        return best

    return reduce(keep_best, records, {})


def grade_distribution(averages):
    initial = dict.fromkeys("ABCDF", 0)
    # fold over the averages, counting letters
    return reduce(
        lambda state, x: {**state, letter_grade(x): state[letter_grade(x)] + 1},
        averages.values(),
        initial,
    )


def student_averages(records):
    def merge(state, row):
        who, _, score = row
        total, n = state.get(who, (0, 0))
        state[who] = (total + score, n + 1)
        return state

    totals = reduce(merge, records, {})
    return {who: total / n for who, (total, n) in totals.items()}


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
