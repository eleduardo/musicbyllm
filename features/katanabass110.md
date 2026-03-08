# Katana Bass 110 MIDI Protocol

The Katana bass 110 protocol has been captured in 
../messages/katana/bas110

Ever file that ends up in .midi has the command and the request and response (if applicable)
to the command. 

All messages use Roland SysEx format:
- Header: `F0 41 00 00 00 00 00 13 12`
- Followed by address bytes, parameter data, checksum, and `F7` (end)
- Checksum is XOR-based over the data section
