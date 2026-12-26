import re
from urllib.parse import urlsplit

CONTACT = ("Meta Platforms, Inc., Unit 28 and 29, The Executive Center, Level 18, "
           "DLF Cyber City, Building No. 5, Tower A, Phase III, Gurgaon 122002, India.")

def trusted(page):
    return urlsplit(page.url).netloc in ('gac.gov.in','www.gac.gov.in') and page.url.startswith('https://')

def field(page, caption):
    # Support associated labels and Bootstrap forms with sibling controls.
    name = re.compile(r'^\s*'+caption, re.I)
    direct = page.get_by_label(name).and_(page.locator('input:visible, textarea:visible, select:visible'))
    if direct.count()==1:
        return direct
    label = page.get_by_text(name).filter(visible=True)
    if label.count()!=1:
        raise ValueError(caption)
    for path in ['..','../..','../../..']:
        found=label.locator(path).locator('textarea:visible, input:visible:not([type=hidden]), select:visible')
        if found.count()==1:
            return found
    raise ValueError(caption)

def put(page, caption, value, kind=''):
    if not trusted(page):
        raise ValueError('origin')
    box=field(page,caption)
    if box.input_value().strip().lower()==value.lower():
        return
    if box.input_value().strip() and kind!='instagram':
        raise ValueError('existing value')
    if kind=='instagram':
        if box.evaluate('e=>e.tagName')=='SELECT':
            option=box.locator('option').filter(has_text=re.compile('^\\s*instagram\\s*$',re.I))
            box.select_option(value=option.get_attribute('value'))
            return
        box.fill('Instagram')
        page.locator('li:visible, [role=option]:visible, .ui-menu-item-wrapper:visible').get_by_text(
            re.compile('^Instagram$',re.I)).or_(page.get_by_text(re.compile('^Instagram$',re.I)).filter(visible=True)).last.click(timeout=3500)
        page.wait_for_timeout(700)
    elif kind=='date' and box.get_attribute('readonly') is not None:
        d,m,y=value.split('/')
        box.click()
        picker=page.locator('.ui-datepicker:visible')
        for _ in range(36):
            month=picker.locator('.ui-datepicker-month')
            year=picker.locator('.ui-datepicker-year')
            a=month.evaluate("e=>e.tagName=='SELECT'?+e.value+1:new Date(e.textContent+' 1, 2000').getMonth()+1")
            b=year.evaluate("e=>+(e.value||e.textContent)")
            delta=(int(y)-b)*12+int(m)-a
            if not delta:
                picker.locator('td:not(.ui-datepicker-other-month) a').filter(has_text=re.compile('^'+str(int(d))+'$')).click()
                break
            picker.locator('.ui-datepicker-prev' if delta<0 else '.ui-datepicker-next').click()
            page.wait_for_timeout(260)
    else:
        if kind=='date' and box.get_attribute('type')=='date':
            value='-'.join(reversed(value.split('/')))
        box.fill(value)
        box.press('Tab')
    if box.input_value().strip().lower()!=value.lower():
        raise ValueError('check value')

def populate(page,data):
    if not trusted(page):
        raise ValueError('Open GAC')
    page.set_default_timeout(2000)
    if not page.get_by_text(re.compile('^Date of Complaint',re.I)).count():
        page.get_by_text(re.compile(r'File New Appeal',re.I)).first.click(timeout=3500)
        page.get_by_text(re.compile('^Date of Complaint',re.I)).first.wait_for(timeout=9000)
    missing=[]
    for caption,value,kind in [
        ('Date of Complaint',data['date'],'date'),
        ('Name of the respondent intermediary','Instagram','instagram'),
        ('Contact details of the Grievance Officer',CONTACT,''),
        ('Subject','INTEGRITY',''),
        ('Brief of Complaint',data['brief'],''),
        ('Justification for invoking',data['why'],''),
        ('Relief Sought',data['relief'],'')]:
        try:
            put(page,caption,value,kind)
        except Exception:
            missing.append(caption)
    return missing
