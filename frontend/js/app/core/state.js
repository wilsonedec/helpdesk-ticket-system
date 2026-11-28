"use strict";

/* State: constants, and the memory of the page (which tab is open, which ticket is selected, and so on).
   This is the first app file that loads. It only holds values. */

const PAGE_SIZE = 25;
const PULSE_SECONDS = 8;             // how often the page asks "did anything change?" (a tiny question)
const FULL_REFRESH_SECONDS = 60;     // and how often it reloads everything anyway (the waiting minutes keep growing)
const PRIORITY_LABELS = { 1: "Urgent", 2: "High", 3: "Normal", 4: "Low" };
const TABS = [
  { key: "waiting", label: "Waiting" },
  { key: "in_progress", label: "In progress" },
  { key: "resolved", label: "Resolved" },
];

const state = {
  me: null,             // the logged-in account
  view: "dashboard",    // dashboard, users, audit or tools
  usersTab: "accounts", // accounts or roster (on the Users page)
  tab: "waiting",       // which ticket list is open
  page: 1,              // which page of that list
  priority: null,       // priority filter (null means all)
  building: "",         // building filter ("" means all)
  selectedId: null,     // the ticket shown in the details card
  search: null,         // { query, mode, total, items } while search results are showing
  pictureTarget: null,  // which ticket the next chosen picture is for ("new-ticket" for the New ticket form)
  newPicture: null,     // the picture chosen in the New ticket form
  photoFile: null,      // the picture chosen in the Change photo dialog
  resetTarget: null,    // who the Reset password dialog is for
  emailTarget: null,    // who the Set email dialog is for

  summary: null,        // numbers for the cards: from /api/summary
  list: null,           // the current page of tickets: from /api/tickets
  detail: null,         // the selected ticket
  feed: { items: [], hasMore: false, loading: false },     // the Recent activity box
  hourly: null,         // tickets by hour
  buildings: [],        // buildings that have tickets
  presets: [],          // the building list from buildings.txt (the drop-down lists)
  staff: [],            // the Users page: administrator and IT staff
  roster: [],           // the Users page: faculty roster
  pending: 0,           // how many new accounts wait for the administrator to approve them
  mail: null,           // the Tools page: is Gmail ready?
  audit: { items: [], page: 1, pages: 1, total: 0, category: "all" },
  inside: null,         // heap and hash table numbers (Tools page)
  bench: null,          // performance test result, or "running"
};

const isStaff = () => state.me.role === "admin" || state.me.role === "staff";
const isAdmin = () => state.me.role === "admin";
