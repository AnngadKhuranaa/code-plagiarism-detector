# Sample batches

Two small classes for demos and regression tests, with planted plagiarism. Every
submission is a working solution; the planted copies were made by hand the way
students disguise copying.

| Batch | Assignment | Submissions | Starter code |
|---|---|---|---|
| `python_lab3.zip` | Lab 3, marks analyser (Python) | 21 | `python/starter.py` |
| `cpp_lab4.zip` | Lab 4, sorted linked-list catalogue (C++) | 20 | `cpp/starter.cpp` |

Students implement four functions in the starter file and keep the provided code
(`load_marks`/`main`, `printBooks`/`main`), so every submission shares the
template. Upload each zip to an assignment whose starter code is the matching
starter file; without it, the template makes innocent students look alike.

## Planted copies (the answer key)

`ground_truth.json` lists them in machine-readable form. Every other pair is
independent work (different algorithms and idioms for the same task).

| Level | What was done | Python | C++ |
|---|---|---|---|
| L1 | whitespace, comments, layout | aisha → nadia | alex → mia |
| L2 | identifiers renamed | ben → omar | bianca → noah |
| L3 | functions reordered, statements swapped | chen → priya | carlos → olga |
| L4 | dead code inserted | divya → quinn | deepa → pablo |
| L5 | loop and conditional forms swapped | emre → rahul | emma → qing |
| L6 | half the functions rewritten | fatima → sofia | farah → rosa |
| chain | L2 copy, then an L1+L3 copy of the copy | gabriel → tomas → uma | george → sam → tara |

The chains should come out as one three-student cluster each.

## Rebuilding the zips

Edit files under `<language>/submissions/`, then:

```sh
python samples/make_zips.py
```
