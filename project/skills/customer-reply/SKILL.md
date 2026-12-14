---
name: customer-reply
description: Write a public update to the customer on a helpdesk ticket. Use when asked to reply to, update or notify a customer about their ticket.
---

# Reply to a customer

Use the helpdesk MCP server's tools.

1. Read the ticket with `get_ticket`, including its comments.
2. Read the customer with `get_customer` to get their name.
3. Write the reply:
   - Start with `Hi <first name>,` on its own.
   - Name the ticket ID.
   - Say what has happened and what happens next, with a time frame if one is known.
   - Keep it under 80 words, friendly and plain.
4. Post it with `add_comment`, `visibility` `public`.
5. Answer with the ticket ID and one line saying the update was sent.

Never put any of these in a public comment: internal comments or their content, approval or reference codes from internal comments, staff names, other customers' details.
