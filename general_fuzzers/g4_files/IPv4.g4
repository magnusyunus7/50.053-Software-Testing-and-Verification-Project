grammar IPv4;

ip
    : octet '.' octet '.' octet '.' octet EOF
    ;

octet
    : INT
    ;

INT
    : [0-9]
    | [1-9][0-9]
    | '1' [0-9][0-9]
    | '2' [0-4][0-9]
    | '25' [0-5]
    ;

WS
    : [ \t\r\n]+ -> skip
    ;