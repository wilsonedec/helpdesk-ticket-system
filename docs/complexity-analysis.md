# Time and space complexity

n is the number of tickets, w the number of waiting tickets, m the number of items being sorted, k how many items are asked for,
P the length of the word searched for, L the length of the text searched, b the number of buckets of the hash table,
u the number of accounts, and r the number of people in the faculty roster.

## Data structures (all written by us)

| Structure | Operation | Time | Space | Why |
| --- | --- | --- | --- | --- |
| Min-heap (waiting line) | Insert a ticket | O(log w) | O(1) extra | The new ticket is added at the end and moves up at most the height of the tree. |
| | Peek the next ticket | O(1) | O(1) | It is always the root. |
| | Extract the next ticket | O(log w) | O(1) | The last item goes to the root and moves down at most the height. |
| | Remove or change a given ticket | O(w) to find it, O(log w) to repair | O(1) | The heap has no index, so the ticket is searched first. |
| | The first k tickets in order | O(w + k log w) | O(w) | A copy is made, then k extractions are done on it. |
| Hash table (chaining, djb2) | Put, get, remove, contains | O(1) average, O(n) worst | O(n + b) | The key is hashed to a bucket, and the buckets stay short. |
| | Resize and rehash | O(n), rare | O(n) | It happens when the table is more than 3/4 full, and the number of buckets doubles, so adding stays O(1) amortized. |
| Stack (Undo, Redo) | Push, pop, peek | O(1) | O(n) | Only the top changes. |
| Doubly linked list (Recent activity) | Add the newest event | O(1) | O(n), capped | It is added at the head. |
| | Read the newest k events | O(k) | O(k) | The list is walked from the head. |

## Algorithms (all written by us)

| Algorithm | Time | Space | Used for |
| --- | --- | --- | --- |
| Heap sift-up and sift-down (priority scheduling) | O(log w) | O(1) | The next ticket, a new ticket, a changed priority |
| Merge sort | O(m log m) in every case | O(m) | In progress and Resolved lists, the oldest waiting tickets, buildings, exports, notifications |
| Knuth-Morris-Pratt search | O(L + P): the failure table costs O(P), and the scan never goes back | O(P) | The keyword search box. Over all tickets it is O(total length of all tickets) |
| djb2 hashing | O(length of the key) | O(1) | Which bucket a key goes to |

## Operations of the system

| What the person does | Time | What it uses |
| --- | --- | --- |
| Add a ticket | O(log w) | Hash table put, heap insert, one database row |
| Process the next ticket | O(log w) | Heap extract-min |
| Find a ticket by ID | O(1) average | Hash table |
| Keyword search | O(total text) | KMP over all tickets |
| Open the Waiting tab (first page) | O(w + k log w) | A part of the heap, in order |
| Open In progress or Resolved | O(n + m log m) | A scan and a merge sort |
| Undo or Redo | O(1) for the stack, O(w) when the ticket is in the heap | Stack, then the store |
| Dashboard numbers | O(n + w log w) | One scan, one merge sort of the waiting tickets |
| The bell | O(n + m log m) | One scan, one merge sort, then the newest 15 |
| History of one ticket | O(a), where a is the number of audit rows | A database search, then a check of the matches |
| Log in with a username or an email | O(1) average, plus the password hashing | Two hash tables |
| A code for Create account or Forgot password: ask, check | O(1) average | Hash table of waiting codes, and the rate limiter |
| Type the employee ID on Create account | O(1) average | Hash table of the roster, and the rate limiter for ID checks |
| Ask for an account (Create account) | O(1) average, plus the password hashing | Hash tables of accounts, emails and the roster |
| Approve or reject a request | O(1) average, plus one database write | Hash tables, then the roster is kept in step |
| Fix your name (Create account or Edit your name) | O(1) average, plus one database write | Hash tables of accounts and of the roster |
| How many requests wait for approval (the numbers on the Users link and the roster tab) | O(u) | One scan of the accounts |
| The faculty roster list (administrator) | O(r log r) | Merge sort by last name, then first name |
| Import a CSV of r people | O(r) average, plus one database write | One hash table check for each row |

## Measured on the development computer

The Tools page runs the same test on your computer ("Run performance test"). The numbers below are in milliseconds for 1,000 operations. Yours will differ, but the pattern is the same: the hash table lookup stays flat while a plain list scan grows with n.

| Tickets | Heap insert | Heap extract | Hash table put | Hash table lookup | Scan of a plain list |
| --- | --- | --- | --- | --- | --- |
| 1,000 | 0.35 | 1.80 | 1.95 | 0.46 | 7.42 |
| 5,000 | 1.75 | 11.29 | 8.63 | 0.57 | 34.49 |
| 10,000 | 3.34 | 24.87 | 18.06 | 0.57 | 72.82 |

Reading the table: the lookup in the hash table does not get slower from 1,000 to 10,000 tickets, but the scan of a plain list becomes about 10 times slower. This is the reason the system keeps the tickets in a hash table.

## Measured through the web routes (the whole path: route, service, data structures)

These times are for one request, in milliseconds (the median of 7 to 10 requests), measured with the Flask test client on the development
computer, with the system holding about 1,000 and then about 5,000 tickets. To repeat it, open Tools and press "Load 1,000 sample tickets", and
watch the Network tab of the browser (F12).

| Request | About 1,000 tickets | About 5,000 tickets |
| --- | --- | --- |
| Dashboard numbers | 2.4 ms | 13.3 ms |
| Waiting list, first page | 0.4 ms | 0.5 ms |
| Resolved list, first page | 0.3 ms | 0.7 ms |
| Keyword search over all tickets | 7.6 ms | 44.3 ms |
| The bell | 2.1 ms | 11.4 ms |
| Add a ticket | 2.3 ms | 2.5 ms |
| Process the next ticket | 2.1 ms | 2.1 ms |

Reading the table: adding and processing a ticket do not get slower with 5 times more tickets, because they only touch the heap and the hash table
(O(log w) and O(1)). The waiting list stays flat because it reads only the first page from the heap. The search, the dashboard and the bell grow
about in line with the number of tickets, as the table of operations says (they scan every ticket once), and they are still far below a tenth of a second.

## Space

The whole system keeps one copy of each ticket in memory (O(n)). The heap stores only a priority, a number and an ID for each waiting ticket, and the hash table stores the tickets themselves. The database is the permanent copy, and memory is rebuilt from it every time the program starts (O(n) once).
