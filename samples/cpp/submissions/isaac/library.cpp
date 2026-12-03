// Lab 4 - Library catalogue as a sorted singly linked list.
// Implement the four functions marked TODO (below main is fine).
// Do not change struct Book, printBooks or main.
#include <iostream>
#include <string>
using namespace std;

struct Book {
    int id;
    string title;
    int year;
    Book* next;
};

// TODO: insert so the list stays sorted by id; ignore an id that already exists.
Book* insertBook(Book* head, int id, const string& title, int year);
// TODO: remove the book with this id, if present.
Book* removeBook(Book* head, int id);
// TODO: return the book with this id, or nullptr.
Book* findBook(Book* head, int id);
// TODO: return how many books were published before the given year.
int countBefore(Book* head, int year);

void printBooks(Book* head) {
    for (Book* b = head; b != nullptr; b = b->next)
        cout << b->id << " " << b->title << " (" << b->year << ")\n";
}

int main() {
    Book* head = nullptr;
    string command;
    while (cin >> command) {
        if (command == "add") {
            int id, year;
            string title;
            cin >> id >> title >> year;
            head = insertBook(head, id, title, year);
        } else if (command == "del") {
            int id;
            cin >> id;
            head = removeBook(head, id);
        } else if (command == "find") {
            int id;
            cin >> id;
            Book* b = findBook(head, id);
            cout << (b ? b->title : "not found") << "\n";
        } else if (command == "before") {
            int year;
            cin >> year;
            cout << countBefore(head, year) << "\n";
        } else if (command == "print") {
            printBooks(head);
        }
    }
    return 0;
}

static int countHelper(Book* node, int year, int acc) {
    return node == nullptr ? acc : countHelper(node->next, year, acc + (node->year < year));
}

int countBefore(Book* head, int year) {
    return countHelper(head, year, 0);
}

Book* findBook(Book* head, int id) {
    while (head != nullptr && head->id < id) head = head->next;
    return (head != nullptr && head->id == id) ? head : nullptr;
}

Book* insertBook(Book* head, int id, const string& title, int year) {
    Book* spot = nullptr;
    for (Book* scan = head; scan != nullptr && scan->id <= id; scan = scan->next) spot = scan;
    if (spot != nullptr && spot->id == id) return head;
    Book* entry = new Book{id, title, year, nullptr};
    if (spot == nullptr) {
        entry->next = head;
        return entry;
    }
    entry->next = spot->next;
    spot->next = entry;
    return head;
}

Book* removeBook(Book* head, int id) {
    Book* target = findBook(head, id);
    if (target == nullptr) return head;
    if (target == head) {
        head = head->next;
    } else {
        Book* scan = head;
        while (scan->next != target) scan = scan->next;
        scan->next = target->next;
    }
    delete target;
    return head;
}
