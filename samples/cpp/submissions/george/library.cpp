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

static Book* makeBook(int id, const string& title, int year) {
    Book* b = new Book;
    b->id = id;
    b->title = title;
    b->year = year;
    b->next = nullptr;
    return b;
}

Book* insertBook(Book* head, int id, const string& title, int year) {
    if (!head) return makeBook(id, title, year);
    if (id == head->id) return head;
    if (id < head->id) {
        Book* b = makeBook(id, title, year);
        b->next = head;
        return b;
    }
    Book* it = head;
    do {
        if (it->next && it->next->id == id) return head;
        if (!it->next || it->next->id > id) {
            Book* b = makeBook(id, title, year);
            b->next = it->next;
            it->next = b;
            return head;
        }
        it = it->next;
    } while (true);
}

Book* removeBook(Book* head, int id) {
    if (!head) return head;
    if (head->id == id) {
        Book* n = head->next;
        delete head;
        return n;
    }
    Book* it = head;
    while (it->next) {
        if (it->next->id == id) {
            Book* dead = it->next;
            it->next = dead->next;
            delete dead;
            return head;
        }
        if (it->next->id > id) break;
        it = it->next;
    }
    return head;
}

Book* findBook(Book* head, int id) {
    while (head) {
        if (head->id == id) return head;
        if (head->id > id) return nullptr;
        head = head->next;
    }
    return nullptr;
}

int countBefore(Book* head, int year) {
    int c = 0;
    while (head) {
        if (head->year < year) ++c;
        head = head->next;
    }
    return c;
}
