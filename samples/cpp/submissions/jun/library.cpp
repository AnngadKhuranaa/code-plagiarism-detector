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

static int length(Book* head) {
    int n = 0;
    for (Book* b = head; b; b = b->next) n++;
    return n;
}

static Book* at(Book* head, int index) {
    for (int i = 0; i < index; i++) head = head->next;
    return head;
}

Book* findBook(Book* head, int id) {
    for (int i = 0, n = length(head); i < n; i++)
        if (at(head, i)->id == id) return at(head, i);
    return nullptr;
}

int countBefore(Book* head, int year) {
    int n = length(head), older = 0;
    for (int i = 0; i < n; i++) older += at(head, i)->year < year;
    return older;
}

Book* insertBook(Book* head, int id, const string& title, int year) {
    int n = length(head), pos = 0;
    while (pos < n && at(head, pos)->id < id) pos++;
    if (pos < n && at(head, pos)->id == id) return head;
    Book* item = new Book{id, title, year, pos < n ? at(head, pos) : nullptr};
    if (pos == 0) return item;
    at(head, pos - 1)->next = item;
    return head;
}

Book* removeBook(Book* head, int id) {
    int n = length(head);
    for (int pos = 0; pos < n; pos++) {
        Book* item = at(head, pos);
        if (item->id != id) continue;
        if (pos == 0) head = item->next;
        else at(head, pos - 1)->next = item->next;
        delete item;
        break;
    }
    return head;
}
