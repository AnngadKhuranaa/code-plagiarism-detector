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

// count books older than `when`
int countBefore(Book* first, int when) {
    int total = 0;
    while (first) {
        if (first->year < when) ++total;
        first = first->next;
    }
    return total;
}

// lookup by key; the list is sorted so we can stop early
Book* findBook(Book* first, int key) {
    while (first) {
        if (first->id == key) return first;
        if (first->id > key) return nullptr;
        first = first->next;
    }
    return nullptr;
}

static Book* newNode(int key, const string& name, int when) {
    Book* node = new Book;
    node->id = key; node->title = name;
    node->year = when; node->next = nullptr;
    return node;
}

Book* removeBook(Book* first, int key) {
    if (!first) return first;
    if (first->id == key) {
        Book* following = first->next;
        delete first;
        return following;
    }
    Book* cursor = first;
    while (cursor->next) {
        if (cursor->next->id == key) {
            Book* doomed = cursor->next;
            cursor->next = doomed->next;
            delete doomed;
            return first;
        }
        if (cursor->next->id > key) break;
        cursor = cursor->next;
    }
    return first;
}

Book* insertBook(Book* first, int key, const string& name, int when) {
    if (!first) return newNode(key, name, when);
    if (key == first->id) return first;
    if (key < first->id) {
        Book* node = newNode(key, name, when);
        node->next = first;
        return node;
    }
    Book* cursor = first;
    do {
        if (cursor->next && cursor->next->id == key) return first;
        if (!cursor->next || cursor->next->id > key) {
            Book* node = newNode(key, name, when);
            node->next = cursor->next; cursor->next = node;
            return first;
        }
        cursor = cursor->next;
    } while (true);
}
