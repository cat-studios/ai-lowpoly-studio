"""
The local crew on the Settings page (pipeline/crew.py): who does what, on which model, and what they know about your taste.

Mounted by web/server.py under /api/crew:
  GET    /api/crew  -> {crew: [{role, name, does, model, notes: [{id, text}]}]}
  DELETE /api/crew  {role, id} -> the same without that note (it never comes back)
"""
import crew


def handle(h, method, parts):
    if method == "DELETE":
        b = h.body_json()
        crew.remove(str(b.get("role") or ""), str(b.get("id") or ""))
    elif method != "GET":
        return h.fail("not found", 404)
    return h.send_json({"crew": crew.people()})
