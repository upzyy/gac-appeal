import json, os, urllib.request

def post(url,payload,key=None,timeout=35):
    headers={'Content-Type':'application/json'}
    if key:
        headers['Authorization']='Bearer '+key
    with urllib.request.urlopen(urllib.request.Request(url,json.dumps(payload).encode(),headers),timeout=timeout) as r:
        return json.load(r)

responses={
    'auto':'The reply identified itself as automated. I have no confirmation that a human reviewed the case.',
    'unclear':'The reply did not explain how the policy applied to my account. I cannot tell whether a person reviewed it.',
    'none':'I have received no response to my grievance after 30 days.'
}

def draft(d):
    note=responses[d['reply']]
    name='@'+d['name']
    base={
        'brief':f"I dispute Instagram’s decision to disable {name} under its Account Integrity policy. I filed a grievance with Instagram on {d['date']}. {note}",
        'why':f"I ask the Committee to review the handling of my grievance under the applicable IT Rules, 2021. I need an explanation of the specific activity Instagram attributes to {name} and how that activity breached its Account Integrity policy. Without those details, I cannot identify the records that would help me challenge a possible error. I request an assessment of the supporting documents and a reasoned decision.",
        'relief':f"Please arrange a human review of {name}, explain the basis for the decision in writing and restore access if the suspension was made in error."}
    key=os.getenv('OPENAI_API_KEY')
    if key:
        try:
            prompt=("Draft a first-person Indian GAC appeal in English. Use only the supplied facts and requests. "
                "Focus on obtaining a reasoned account-specific explanation under the IT Rules 2021. "
                "Do not infer a missing human review or invent evidence, legal duties or other dates. "
                "Return JSON only with string keys brief (Brief of Complaint, max 950 characters), "
                "why (Justification for Appeal, max 220 words), relief (Relief Sought, max 470 characters). "
                "Include the exact @handle and complaint date in brief.")
            result=post('https://api.openai.com/v1/chat/completions',{
                'model':os.getenv('OPENAI_MODEL','gpt-4.1-mini'),'store':False,
                'response_format':{'type':'json_object'},
                'messages':[{'role':'system','content':prompt},{'role':'user','content':json.dumps(base)}]},key)
            x=json.loads(result['choices'][0]['message']['content'])
            if (all(isinstance(x[k],str) and x[k].strip() for k in base)
                and name in x['brief'] and d['date'] in x['brief']
                and len(x['brief'])<=1000 and len(x['why'].split())<=250
                and len(x['relief'])<=500 and len(x['why'])<=1750
                and (d['reply']=='auto' or not any(t in str(x).lower() for t in ['automat','bot reply']))):
                return {k:x[k] for k in base},'AI draft'
        except Exception:
            pass
    return base,'Local template'
