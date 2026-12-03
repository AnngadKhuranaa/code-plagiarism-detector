"""Small student-style solutions used by the detection tests.

ORIGINAL_* is a solution; RENAMED_* renames every identifier and adds comments;
REFORMATTED_* changes only layout; UNRELATED_* solves the same task independently.
"""

ORIGINAL_PY = """\
import sys


def read_scores(path):
    scores = {}
    with open(path) as handle:
        for line in handle:
            name, value = line.strip().split(",")
            scores.setdefault(name, []).append(int(value))
    return scores


def average(values):
    if not values:
        return 0.0
    return sum(values) / len(values)


def grade(avg):
    if avg >= 90:
        return "A"
    elif avg >= 75:
        return "B"
    elif avg >= 60:
        return "C"
    return "F"


def main():
    scores = read_scores(sys.argv[1])
    for name in sorted(scores):
        avg = average(scores[name])
        print(f"{name}: {avg:.1f} {grade(avg)}")


if __name__ == "__main__":
    main()
"""

RENAMED_PY = """\
# Lab 3 - my own work
import sys


def load_marks(filename):
    # read every row of the csv
    marks = {}
    with open(filename) as fh:
        for row in fh:
            student, mark = row.strip().split(";")
            marks.setdefault(student, []).append(int(mark))
    return marks


def mean(nums):
    if not nums:
        return 0.0  # avoid dividing by zero
    return sum(nums) / len(nums)


def letter(m):
    if m >= 85:
        return "Excellent"
    elif m >= 70:
        return "Good"
    elif m >= 50:
        return "Pass"
    return "Fail"


def run():
    marks = load_marks(sys.argv[1])
    for student in sorted(marks):
        m = mean(marks[student])
        print(f"{student} -> {m:.2f} ({letter(m)})")


if __name__ == "__main__":
    run()
"""

REFORMATTED_PY = """\
import sys
def read_scores(path):
    scores = { }


    with open( path ) as handle:
        for line in handle:
            name, value = line.strip(
            ).split(  ","  )
            scores.setdefault(name,
                              []).append(int(value))
    return scores
def average(values):
    if not values: return 0.0
    return sum(values)/len(values)
def grade(avg):
    if avg>=90: return "A"
    elif avg>=75: return "B"
    elif avg>=60: return "C"
    return "F"
def main():
    scores = read_scores(sys.argv[1])
    for name in sorted(scores):
        avg = average(scores[name]); print(f"{name}: {avg:.1f} {grade(avg)}")
if __name__ == "__main__": main()
"""

UNRELATED_PY = """\
import csv
from collections import defaultdict
from statistics import mean

LETTERS = [(90, "A"), (75, "B"), (60, "C")]


def letter_for(mark):
    return next((letter for cutoff, letter in LETTERS if mark >= cutoff), "F")


def load(filename):
    table = defaultdict(list)
    with open(filename, newline="") as f:
        for student, mark in csv.reader(f):
            table[student].append(float(mark))
    return table


if __name__ == "__main__":
    import sys

    results = load(sys.argv[1])
    width = max(map(len, results), default=0)
    for student, marks in sorted(results.items()):
        m = mean(marks)
        print(student.ljust(width), round(m, 1), letter_for(m))
"""

ORIGINAL_CPP = """\
#include <iostream>
#include <vector>
using namespace std;

int partition(vector<int>& a, int low, int high) {
    int pivot = a[high];
    int i = low - 1;
    for (int j = low; j < high; j++) {
        if (a[j] <= pivot) {
            i++;
            swap(a[i], a[j]);
        }
    }
    swap(a[i + 1], a[high]);
    return i + 1;
}

void quickSort(vector<int>& a, int low, int high) {
    if (low < high) {
        int p = partition(a, low, high);
        quickSort(a, low, p - 1);
        quickSort(a, p + 1, high);
    }
}

int main() {
    int n;
    cin >> n;
    vector<int> a(n);
    for (int i = 0; i < n; i++) cin >> a[i];
    quickSort(a, 0, n - 1);
    for (int x : a) cout << x << " ";
    cout << endl;
    return 0;
}
"""

RENAMED_CPP = """\
// Assignment 2: sorting
#include <iostream>
#include <vector>
using namespace std;

/* split the array around the last element */
int split(vector<int>& arr, int lo, int hi) {
    int piv = arr[hi];
    int k = lo - 1;
    for (int m = lo; m < hi; m++) {
        if (arr[m] <= piv) {
            k++;
            swap(arr[k], arr[m]);
        }
    }
    swap(arr[k + 1], arr[hi]);
    return k + 1;
}

void sortRange(vector<int>& arr, int lo, int hi) {
    if (lo < hi) {
        int mid = split(arr, lo, hi);  // pivot index
        sortRange(arr, lo, mid - 1);
        sortRange(arr, mid + 1, hi);
    }
}

int main() {
    int count;
    cin >> count;
    vector<int> arr(count);
    for (int t = 0; t < count; t++) cin >> arr[t];
    sortRange(arr, 0, count - 1);
    for (int v : arr) cout << v << ", ";
    cout << endl;
    return 0;
}
"""

REFORMATTED_CPP = """\
#include <iostream>
#include <vector>
using namespace std;
int partition(vector<int>& a,int low,int high)
{
  int pivot=a[high]; int i=low-1;
  for(int j=low;j<high;j++)
  {
    if(a[j]<=pivot)
    {
      i++; swap(a[i],a[j]);
    }
  }
  swap(a[i+1],a[high]); return i+1;
}
void quickSort(vector<int>& a,int low,int high)
{
  if(low<high)
  {
    int p=partition(a,low,high);
    quickSort(a,low,p-1); quickSort(a,p+1,high);
  }
}
int main()
{
  int n; cin>>n; vector<int> a(n);
  for(int i=0;i<n;i++) cin>>a[i];
  quickSort(a,0,n-1);
  for(int x:a) cout<<x<<" ";
  cout<<endl; return 0;
}
"""

UNRELATED_CPP = """\
#include <bits/stdc++.h>

std::vector<long> merge_sorted(const std::vector<long>& left, const std::vector<long>& right) {
    std::vector<long> out;
    out.reserve(left.size() + right.size());
    size_t l = 0, r = 0;
    while (l < left.size() && r < right.size())
        out.push_back(left[l] <= right[r] ? left[l++] : right[r++]);
    out.insert(out.end(), left.begin() + l, left.end());
    out.insert(out.end(), right.begin() + r, right.end());
    return out;
}

std::vector<long> merge_sort(const std::vector<long>& v) {
    if (v.size() < 2) return v;
    auto middle = v.begin() + v.size() / 2;
    return merge_sorted(merge_sort({v.begin(), middle}), merge_sort({middle, v.end()}));
}

int main() {
    std::vector<long> values;
    long value;
    while (std::cin >> value) values.push_back(value);
    for (long x : merge_sort(values)) std::printf("%ld\\n", x);
}
"""

STARTER_PY = '''\
import sys


def read_matrix(path):
    """Provided: read a whitespace-separated integer matrix."""
    with open(path) as handle:
        rows = [line.split() for line in handle if line.strip()]
    return [[int(value) for value in row] for row in rows]


def print_matrix(matrix):
    for row in matrix:
        print(" ".join(str(value) for value in row))


def solve(matrix):
    # TODO: return the matrix rotated 90 degrees clockwise
    pass


if __name__ == "__main__":
    print_matrix(solve(read_matrix(sys.argv[1])))
'''


def with_solution(body: str) -> str:
    """The starter file with the student's own ``solve`` body filled in."""
    return STARTER_PY.replace(
        "    # TODO: return the matrix rotated 90 degrees clockwise\n    pass\n", body
    )


STARTER_STUDENT_A = with_solution(
    """\
    size = len(matrix)
    result = [[0] * size for _ in range(size)]
    for r in range(size):
        for c in range(size):
            result[c][size - 1 - r] = matrix[r][c]
    return result
"""
)

STARTER_STUDENT_B = with_solution(
    """\
    return [list(reversed(column)) for column in zip(*matrix)]
"""
)

# ORIGINAL_PY with its functions in a different order.
REORDERED_PY = "\n\n\n".join(ORIGINAL_PY.split("\n\n\n")[i] for i in (0, 3, 2, 4, 1, 5))

REORDERED_CPP = """\
#include <iostream>
#include <vector>
using namespace std;

void quickSort(vector<int>& a, int low, int high);
int partition(vector<int>& a, int low, int high);

int main() {
    int n;
    cin >> n;
    vector<int> a(n);
    for (int i = 0; i < n; i++) cin >> a[i];
    quickSort(a, 0, n - 1);
    for (int x : a) cout << x << " ";
    cout << endl;
    return 0;
}

void quickSort(vector<int>& a, int low, int high) {
    if (low < high) {
        int p = partition(a, low, high);
        quickSort(a, low, p - 1);
        quickSort(a, p + 1, high);
    }
}

int partition(vector<int>& a, int low, int high) {
    int pivot = a[high];
    int i = low - 1;
    for (int j = low; j < high; j++) {
        if (a[j] <= pivot) {
            i++;
            swap(a[i], a[j]);
        }
    }
    swap(a[i + 1], a[high]);
    return i + 1;
}
"""

LOOP_STATEMENT = "        total += values[i] * weights[i]\n"
CHANGED_STATEMENT = "        total = max(values[i], weights[i] - offset)\n"


def loop_program(changed: int, size: int = 8) -> str:
    """ORIGINAL_PY plus a loop of ``size`` statements, the first ``changed`` rewritten."""
    body = CHANGED_STATEMENT * changed + LOOP_STATEMENT * (size - changed)
    return ORIGINAL_PY + (
        "\n\ndef weighted(values, weights, offset):\n"
        "    total = 0\n"
        "    for i in range(len(values)):\n"
        f"{body}"
        "    return total\n"
    )
