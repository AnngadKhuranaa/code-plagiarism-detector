// Lab 4 - Library catalogue as a sorted singly linked list.
// Implement the four functions marked TODO (below main is fine).
// Do not change struct Book, printBooks or main.
#include <iostream>
#include <string>
#include <map>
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

Book* insertBook(Book* head, int id, const string& title, int year) {
    map<int, Book*> byId;
    for (Book* b = head; b; b = b->next) byId[b->id] = b;
    if (byId.count(id)) return head;
    byId[id] = new Book{id, title, year, nullptr};
    Book* first = nullptr;
    Book* last = nullptr;
    for (auto& entry : byId) {
        Book* b = entry.second;
        b->next = nullptr;
        if (!first) first = b;
        else last->next = b;
        last = b;
    }
    return first;
}

Book* removeBook(Book* head, int id) {
    Book* previous = nullptr;
    for (Book* b = head; b; previous = b, b = b->next) {
        if (b->id == id) {
            (previous ? previous->next : head) = b->next;
            delete b;
            return head;
        }
    }
    return head;
}

Book* findBook(Book* head, int id) {
    map<int, Book*> byId;
    for (Book* b = head; b; b = b->next) byId[b->id] = b;
    auto found = byId.find(id);
    return found == byId.end() ? nullptr : found->second;
}

int countBefore(Book* head, int year) {
    int result = 0;
    for (Book* b = head; b; b = b->next) result += b->year < year ? 1 : 0;
    return result;
}
