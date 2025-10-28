# GitHub API Flow - Before and After

## BEFORE (Buggy)
```
1. Call: /orgs/{org}/repos
   Response: [
     {
       "name": "repo1",
       "fork": true,
       // NO parent field! ❌
     }
   ]

2. Try to access repo.get('parent')
   Result: None (parent field doesn't exist)
   
3. Skip the fork (incorrectly)
```

## AFTER (Fixed)
```
1. Call: /orgs/{org}/repos
   Response: [
     {
       "name": "repo1",
       "fork": true,  ✓ We see it's a fork
     }
   ]

2. For each fork, call: /repos/{owner}/{repo}
   Response: {
     "name": "repo1",
     "fork": true,
     "parent": {  ✓ Parent field IS included here!
       "full_name": "upstream-owner/repo1",
       "owner": {"login": "upstream-owner"},
       "name": "repo1",
       "html_url": "https://github.com/upstream-owner/repo1"
     }
   }

3. Successfully extract parent information
   Result: ForkInfo object created with full details ✓
```

## Key Difference
- `/orgs/{org}/repos` - Returns **list** of repos, minimal fields
- `/repos/{owner}/{repo}` - Returns **full details** for single repo, includes parent

## Performance Impact
- Additional API call per fork
- Mitigated by 0.1s delay between calls
- Only fetches details for forks (not all repos)
