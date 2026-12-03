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
    for (Book* b = head; b; b = b->next)
        if (b->id == id) return head;
    Book* fresh = new Book{id, title, year, head};
    Book* b = fresh;
    while (b->next && b->id > b->next->id) {  // bubble the new data into place
        swap(b->id, b->next->id);
        swap(b->title, b->next->title);
        swap(b->year, b->next->year);
        b = b->next;
    }
    return fresh;
}

Book* removeBook(Book* head, int id) {
    Book* b = head;
    while (b && b->id != id) b = b->next;
    if (!b) return head;
    if (b->next) {  // copy the next node over this one, then drop the next node
        Book* nxt = b->next;
        b->id = nxt->id;
        b->title = nxt->title;
        b->year = nxt->year;
        b->next = nxt->next;
        delete nxt;
        return head;
    }
    if (b == head) {
        delete head;
        return nullptr;
    }
    Book* p = head;
    while (p->next != b) p = p->next;
    p->next = nullptr;
    delete b;
    return head;
}

Book* findBook(Book* head, int id) {
    Book* b = head;
    for (; b && b->id != id; b = b->next) {
    }
    return b;
}

int countBefore(Book* head, int year) {
    int answer = 0;
    for (Book* b = head; b; b = b->next) {
        if (b->year >= year) continue;
        answer++;
    }
    return answer;
}
