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
    Book dummy{0, "", 0, head};
    Book* walker = &dummy;
    while (walker->next != nullptr && walker->next->id < id) {
        walker = walker->next;
    }
    if (walker->next != nullptr && walker->next->id == id) {
        return dummy.next;
    }
    Book* fresh = new Book;
    fresh->id = id;
    fresh->title = title;
    fresh->year = year;
    fresh->next = walker->next;
    walker->next = fresh;
    return dummy.next;
}

Book* removeBook(Book* head, int id) {
    Book dummy{0, "", 0, head};
    Book* walker = &dummy;
    while (walker->next != nullptr) {
        if (walker->next->id == id) {
            Book* gone = walker->next;
            walker->next = gone->next;
            delete gone;
            break;
        }
        walker = walker->next;
    }
    return dummy.next;
}

Book* findBook(Book* head, int id) {
    Book* walker = head;
    while (walker != nullptr) {
        if (walker->id == id) {
            return walker;
        }
        walker = walker->next;
    }
    return nullptr;
}

int countBefore(Book* head, int year) {
    int total = 0;
    Book* walker = head;
    while (walker != nullptr) {
        if (walker->year < year) {
            total = total + 1;
        }
        walker = walker->next;
    }
    return total;
}
