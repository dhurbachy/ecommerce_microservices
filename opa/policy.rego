package kong.authz

import future.keywords.if
import future.keywords.in

default allow := false

required_permission := "order:create" if {
    input.method == "POST"
    input.path == "/api/v1/orders/"
}

required_permission := "order:read" if {
    input.method == "GET"
    startswith(input.path, "/api/v1/orders")
}

allow if {
    required_permission in input.permissions
}