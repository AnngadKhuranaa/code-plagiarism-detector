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
    while (head) {
        items.push_back(head);
        head = head->next;
    }
    return items;
}

static Book* relink(vector<Book*>& items) {
    if (items.empty()) {
        return nullptr;
    }
    size_t i = 0;
    while (i + 1 < items.size()) {
        items[i]->next = items[i + 1];
        i++;
    }
    items.back()->next = nullptr;
    return items.front();
}

Book* insertBook(Book* head, int id, const string& title, int year) {
    vector<Book*> items = toVector(head);
    for (size_t i = 0; i < items.size(); i++) {
        if (items[i]->id == id) {
            return head;
        }
    }
    items.push_back(new Book{id, title, year, nullptr});
    sort(items.begin(), items.end(), [](Book* a, Book* b) { return a->id < b->id; });
    return relink(items);
}

Book* removeBook(Book* head, int id) {
    vector<Book*> items = toVector(head);
    auto it = find_if(items.begin(), items.end(), [id](Book* b) { return b->id == id; });
    if (it == items.end()) {
        return relink(items);
    }
    delete *it;
    items.erase(it);
    return relink(items);
}

Book* findBook(Book* head, int id) {
    vector<Book*> items = toVector(head);
    auto it = find_if(items.begin(), items.end(), [id](Book* b) { return b->id == id; });
    if (it == items.end()) {
        return nullptr;
    }
    return *it;
}

int countBefore(Book* head, int year) {
    vector<Book*> items = toVector(head);
    int older = 0;
    for (Book* b : items) {
        if (b->year < year) older++;
    }
    return older;
}
