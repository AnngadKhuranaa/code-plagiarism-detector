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

Book* insertBook(Book* head, int id, const string& title, int year) {
    Book** link = &head;
    while (*link && (*link)->id < id) link = &(*link)->next;
    if (*link && (*link)->id == id) return head;
    *link = new Book{id, title, year, *link};
    return head;
}

Book* removeBook(Book* head, int id) {
    for (Book** link = &head; *link; link = &(*link)->next) {
        if ((*link)->id == id) {
            Book* victim = *link;
            *link = victim->next;
            delete victim;
            break;
        }
    }
    return head;
}

Book* findBook(Book* head, int id) {
    Book* p = head;
    while (p && p->id != id) p = p->next;
    return p;
}

int countBefore(Book* head, int year) {
    int n = 0;
    Book* p = head;
    while (p) {
        n += p->year < year;
        p = p->next;
    }
    return n;
}
