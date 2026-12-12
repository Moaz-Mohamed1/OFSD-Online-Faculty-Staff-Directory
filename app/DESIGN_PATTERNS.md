# Design patterns in OFSD

## 1. Singleton (creational): `Database` in server.py

**Problem:** every request needs the same SQLite connection. Opening a new one per request wastes resources and makes write access harder to control.

**Where:** `Database.instance()` returns the one shared connection. `OFSD` gets it with `Database.instance(path).conn`. `Database.reset()` is used only by `make_app()` (tests and seeding).

**Trade-off:** it is global state, so tests call `reset()` to start each case clean.

## 2. Observer (behavioural): `ChangeRequestSubject` in server.py

**Problem:** approving or rejecting a change must also notify users (FR-7) and write the audit log (FR-11c, NFR-12). Putting that inside `decide()` mixes approval with side effects.

**Where:** the subject is `ChangeRequestSubject`, which sends the events `submitted`, `approved` and `rejected`. The observers are `NotificationObserver` and `AuditObserver`. The controllers only call `app.events.notify(...)`.

**Benefit:** a new reaction (for example an email gateway) is a new observer class. `decide()` does not change.

**Trade-off:** an error in one observer is printed and does not stop the save, as section 9.9 requires for email.

## UML: class diagram (Mermaid)

Paste this into a Mermaid viewer (GitHub, Notion, mermaid.live) to draw it, or redraw it in the tool used for section 10.

```mermaid
classDiagram
    class Database {
        -_instance$
        +conn
        +instance(path)$ Database
        +reset(path)$ Database
    }
    class OFSD {
        +db
        +events
        +sessions
        +handle(method, url, body, token)
    }
    class ChangeRequestSubject {
        -_observers
        +attach(observer)
        +notify(event, payload)
    }
    class Observer {
        <<interface>>
        +update(event, payload)
    }
    class NotificationObserver {
        +update(event, payload)
    }
    class AuditObserver {
        +update(event, payload)
    }
    OFSD ..> Database : uses singleton
    OFSD *-- ChangeRequestSubject
    ChangeRequestSubject o-- Observer
    Observer <|.. NotificationObserver
    Observer <|.. AuditObserver
```

## Points to explain in the discussion

- **Why a Singleton?** SQLite supports one writer at a time, so one shared connection keeps access simple. The cost is global state, which is why `reset()` exists for tests.
- **Why an Observer?** `decide()` only says what happened. Who reacts (notification, audit, later email) is decided by the observers. This keeps the approval logic in `ChangeRequest`, as section 7 requires.
- **What if an observer fails?** The error is printed and the approval is still saved. Notifications are not lost silently, because the decision itself is always saved first.
