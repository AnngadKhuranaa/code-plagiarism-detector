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

Book* findBook(Book* head, int id) {
    Book* node;
    for (node = head; node != NULL; node = node->next) {
        if (node->id == id) {
            break;
        }
    }
    return node;
}

Book* insertBook(Book* head, int id, const string& title, int year) {
    Book* before = NULL;
    Book* after = head;
    while (after != NULL && after->id <= id) {
        if (after->id == id) return head;
        before = after;
        after = after->next;
    }
    Book* added = new Book{id, title, year, after};
    if (before == NULL) return added;
    before->next = added;
    return head;
}

Book* removeBook(Book* head, int id) {
    if (head == NULL) {
        return NULL;
    }
    if (head->id == id) {
        Book* second = head->next;
        delete head;
        return second;
    }
    for (Book* node = head; node->next != NULL; node = node->next) {
        if (node->next->id == id) {
            Book* target = node->next;
            node->next = target->next;
            delete target;
            return head;
        }
    }
    return head;
}

int countBefore(Book* head, int year) {
    if (head == NULL) return 0;
    int rest = countBefore(head->next, year);
    return head->year < year ? rest + 1 : rest;
}
