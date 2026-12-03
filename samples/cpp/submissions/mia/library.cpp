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

// ---------------- my implementation ----------------

/* Insert keeping the list sorted by id. */
Book* insertBook(Book* head, int id, const string& title, int year)
{
    Book* prev = nullptr;
    Book* cur = head;

    // find the first node with id >= the new id
    while (cur != nullptr && cur->id < id)
    {
        prev = cur;
        cur = cur->next;
    }
    if (cur != nullptr && cur->id == id) return head;   // duplicate

    Book* node = new Book{ id, title, year, cur };
    if (prev == nullptr) return node;
    prev->next = node;
    return head;
}

/* Remove a node by id. */
Book* removeBook(Book* head, int id)
{
    Book* prev = nullptr;
    Book* cur = head;
    while (cur != nullptr && cur->id != id)
    {
        prev = cur;
        cur = cur->next;
    }
    if (cur == nullptr) return head;

    if (prev == nullptr) head = cur->next;
    else prev->next = cur->next;
    delete cur;
    return head;
}

Book* findBook(Book* head, int id)
{
    for (Book* cur = head; cur != nullptr; cur = cur->next)
        if (cur->id == id) return cur;
    return nullptr;
}

int countBefore(Book* head, int year)
{
    int count = 0;
    for (Book* cur = head; cur != nullptr; cur = cur->next)
        if (cur->year < year) count++;
    return count;
}
