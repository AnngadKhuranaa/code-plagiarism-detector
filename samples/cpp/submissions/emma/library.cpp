// Lab 4 - Library catalogue as a sorted singly linked list.
// Implement the four functions marked TODO (below main is fine).
// Do not change struct Book, printBooks or main.
#include <iostream>
#include <string>
#include <vector>
#include <algorithm>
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

static vector<Book*> toVector(Book* head) {
    vector<Book*> items;
    for (; head; head = head->next) items.push_back(head);
    return items;
}

static Book* relink(vector<Book*>& items) {
    for (size_t i = 0; i + 1 < items.size(); ++i) items[i]->next = items[i + 1];
    if (items.empty()) return nullptr;
    items.back()->next = nullptr;
    return items.front();
}

Book* insertBook(Book* head, int id, const string& title, int year) {
    vector<Book*> items = toVector(head);
    for (Book* b : items) if (b->id == id) return head;
    items.push_back(new Book{id, title, year, nullptr});
    sort(items.begin(), items.end(), [](Book* a, Book* b) { return a->id < b->id; });
    return relink(items);
}

Book* removeBook(Book* head, int id) {
    vector<Book*> items = toVector(head);
    auto it = find_if(items.begin(), items.end(), [id](Book* b) { return b->id == id; });
    if (it != items.end()) {
        delete *it;
        items.erase(it);
    }
    return relink(items);
}

Book* findBook(Book* head, int id) {
    vector<Book*> items = toVector(head);
    auto it = find_if(items.begin(), items.end(), [id](Book* b) { return b->id == id; });
    return it == items.end() ? nullptr : *it;
}

int countBefore(Book* head, int year) {
    vector<Book*> items = toVector(head);
    return count_if(items.begin(), items.end(), [year](Book* b) { return b->year < year; });
}
