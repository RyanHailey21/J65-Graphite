import csv,xlsxwriter as x
book=x.Workbook('purchasing/J65-Amazon.xlsx')
def style(bg='EEF4F5',money=False,fg='152E44'):
 return book.add_format(dict(bg_color='#'+bg,font_color='#'+fg,text_wrap=True,valign='vcenter',num_format='"$"0.00' if money else 'General'))
h=style('11283E',False,'FFFFFF');green=style('086D71',False,'FFFFFF');link=style('EEF4F5',False,'0057A0');plain=style();money=style(money=True);edit=style('FFECBC',True)
def tab(n,title,widths,header):
 s=book.add_worksheet(n);s.merge_range(0,0,0,len(widths)-1,title,h);s.set_row(0,35);s.write_row(1,0,header,green);s.set_row(1,26)
 for i,w in enumerate(widths):s.set_column(i,i,w)
 s.hide_gridlines(2);s.freeze_panes(2,1);s.set_landscape();s.fit_to_pages(1,1);s.set_zoom(85);return s
rows=[
['Controller','MKS ESP32 FOC integrated • WROOM-32D','B0FGD1T5FD',26.50,'Conditional price. Verify V1.0 pinout, continuous current and sensing before buying. 10 mΩ at gain 50 fails the torque screen.'],
['Bearings','XIKE 6005ZZ • 25 × 47 × 12 mm • four','B07SCVCJCZ',8.89,'One crank support, one disc bearing and two output bearings. Metal shields.'],
['Fasteners','M3 × 0.5 × 40 socket cap • fully threaded 304 • 30 pcs','B0GCSBXVXW',6.99,'28 used with fixture. Verify full thread, Ø5.5 heads. Trim lengths on second tab.'],
['Encoders','HiLetgo AS5600 • two boards with magnets','B09KGWC1PT',7.99,'Check two 23 mm square modules and two Ø6 × 2.5 diametric magnets. Confirm dimensions, pull-ups and pinout.'],
['Filament','PETG black 1.75 mm • 1 kg','B0H2VZMVZ5',8.99,'Estimate 845 g plus 29 g for coupons. Re-slice for your printer.']]
s=tab('Single joint','J65    /    SINGLE ACTUATOR     •     local address     /     11 DEC 2026    •    5 Amazon packs    /    amber prices are editable',[17,36,18,8,13,13,12,49],['Purpose','Buy one pack of each','ASIN','Qty','Pack USD','Line USD','Amazon','Acceptance check'])
with open('purchasing/J65-Amazon.csv','w',encoding='utf-8',newline='') as g:
 w=csv.writer(g);w.writerow(['Buy','Spec','ASIN','Qty','USD','URL','Checks'])
 for i,(a,b,c,p,d) in enumerate(rows,2):
  url='https://www.amazon.com/dp/'+c;w.writerow([a,b,c,1,p,url,d])
  s.set_row(i,59);s.write_row(i,0,[a,b,c,1],plain);s.write(i,4,p,edit);s.write_formula(i,5,f'=D{i+1}*E{i+1}',money,p);s.write_url(i,6,url,link,'Open ↗');s.write(i,7,d,plain)
for i,(n,v) in enumerate([('Listed merchandise',('=SUM(F3:F7)',59.36)),('Extra supplies and wiring if needed',0),('Tax and shipping if applicable',0),('Your spend',('=SUM(F8:F10)',59.36)),('Left below $60',('=60-F11',.64))],7):
 s.merge_range(i,0,i,4,n,green);s.set_row(i,23)
 if type(v)==tuple:s.write_formula(i,5,*[v[0],money,v[1]])
 else:s.write(i,5,v,edit)
for i,t in enumerate(['Price scope • Motor supplied. Reuse sensor wire, power leads, solder, compatible grease, adhesive, USB programming lead, tools and protected bench supply. Zero entries above assume all of these are on hand.','This is a listing snapshot before checkout. Recheck delivery to the destination. Dates, versions, tax and pricing may change. The controller price came from Amazon results. Its detail page required a human check.','The $0.64 headroom cannot fund another spool or a missing wiring kit. Select one matched build. Do not use the older J119 housing, cover, crank or disc. Torque is a design target pending physical load and thermal testing.'],13):
 s.merge_range(i,0,i,7,t,plain);s.set_row(i,34)
s=tab('Manufacturing','CUT AND PRINT    •    M3 under-head lengths    /    Count one set only',[29,20,10,65],['Interface','Size','Qty','Note'])
for i,r in enumerate([['Base','M3 × 6',4,'Check winding clearance.'],['Motor bell','M3 × 8',4,'Check available M3 depth.'],['Rear sensor','M3 × 16',2,'Rear cap into cradle.'],['Front race','M3 × 16',6,'Front cover to housing.'],['Robot arm','M3 × 16',4,'Recess heads completely.'],['Load sensor','M3 × 25',2,'Arm into P04.'],['Cradle','M3 × 40',3,'Uncut.'],['Fixture','M3 × 16',3,'For 9 mm bench plate. Alternating taps at 120°.'],['Sensor wiring','4 conductors',2,'Reuse two short cables, about 225 mm each, plus supply leads.'],['Motor','5010 360 KV',1,'Supplied. Confirm geometry and rotating shaft tail before printing.']],2):
 s.set_row(i,26);s.write_row(i,0,r,plain)
s.write_row(13,0,['Print ID','Solid J65 g','Qty','Component'],green)
for i,r in enumerate(csv.DictReader(open('reports/Print-check.csv')),14):
 s.write_row(i,0,[r['Part'],round(float(r['CAD mm3'])*.00127,2),1,['Track housing','Motor cradle','Rear sensor bracket','Front race','Sensor bridge','Tail adapter','Eccentric','Disc','Carrier with six integral posts','Link'][i-14]],plain)
book.close()
