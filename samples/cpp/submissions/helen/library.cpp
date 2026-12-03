// Lab 4 - Library catalogue as a sorted singly linked list.
// Implement the four functions marked TODO (below main is fine).
// Do not change struct Book, printBooks or main.
#include <iostream>
#include <string>
#include <functional>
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

static Book* walk(Book* head, const function<bool(Book*)>& stop) {
    while (head && !stop(head)) head = head->next;
    return head;
}

Book* findBook(Book* head, int id) {
    return walk(head, [id](Book* b) { return b->id == id; });
}

int countBefore(Book* head, int year) {
    int count = 0;
    walk(head, [&](Book* b) {
        if (b->year < year) count++;
        return false;
    });
    return count;
}

Book* insertBook(Book* head, int id, const string& title, int year) {
    if (findBook(head, id)) return head;
    if (!head || head->id > id) return new Book{id, title, year, head};
    Book* before = walk(head, [id](Book* b) { return !b->next || b->next->id > id; });
    before->next = new Book{id, title, year, before->next};
    return head;
}

Book* removeBook(Book* head, int id) {
    if (!head) return head;
    if (head->id == id) {
        Book* next = head->next;
        delete head;
        return next;
    }
    Book* before = walk(head, [id](Book* b) { return b->next && b->next->id == id; });
    if (before) {
        Book* doomed = before->next;
        before->next = doomed->next;
        delete doomed;
    }
    return head;
}
