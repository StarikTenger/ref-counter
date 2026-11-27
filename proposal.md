# Context
I use handwritten notes and sometimes it would be handy to insert URLs. But how do I paste a URL into my notes from browser? Basic idea: it's simple to copy URL from browser and paste it somewhere where I can see it's number. In my notebbok I would just write a URL number. How to access the utility? Terminal of course. Smth like:
```sh
ref add *url* *comment* # to add new URL, prints its number. Comment is optional
ref get *number* # prints URL by number
ref open *number* # opens URL by number
```

# Objective 
a simple script to manage URLs written in python. NO dependencies, use plain text file as a database (.csv format would be nice). Once the script is done I will add it myself to the path. Script should be readable, comments only when needed

Some other commands in mind: 
- `ref flush` -- flushes the database, asks for confirmation. Creates a backup before flushing
- `ref display` -- display all the references 
- `ref html` -- serialize references as html file, open it immediately

# TODO
- Shorter command: `ref *link*` as an alternative to `ref add *link*`
- autocomplete
- `ref *link* this is a comment` -- don't expect comment to be in ""
- delete: when deleting last link(s), link counter decreases. For example I add links 1,2,3, delete 3 add new one -> it is 3 again. The key moment is that EXISING links DO NOT change numbers
- aliases? like ref e instead of ref edit

# TODO 17 MAR 2026
backup management:
- access by backup number
- autocomplete
- backup preview

better help:
- show command arguments. ex.: backup  help doesn't show how to specify backup name. Probably same situation for other help menus
- some commands help menus lack description

Comments: parentheses () doen't work. Bash restriction or not?

BIG ascii art numbers? https://codegolf.stackexchange.com/questions/281966/increment-an-ascii-art-number

Edit last as default option

Option to open .csv file. As for me it would be easier to edit plaintext than deal with `ref edit`

Autoupdate html on change (if html file exists)

When asking for deletion confirmation, show which entry you are going to delete


# For later
Browser extension: quickly save the link