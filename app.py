import os
import sqlite3
from datetime import date
from pathlib import Path
from flask import Flask, g, render_template, request, redirect, url_for, flash, abort

app = Flask(__name__)
app.config.update(DATABASE=os.environ.get('TRACKER_DB', str(Path(__file__).parent / 'data' / 'tracker.sqlite3')), SECRET_KEY=os.environ.get('SECRET_KEY', 'local-development-only'))

SCHEMA = '''
CREATE TABLE IF NOT EXISTS exercises (id INTEGER PRIMARY KEY, name TEXT NOT NULL, muscle TEXT NOT NULL, description TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS workouts (id INTEGER PRIMARY KEY, day TEXT NOT NULL, name TEXT NOT NULL, note TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS sets (id INTEGER PRIMARY KEY, workout_id INTEGER NOT NULL REFERENCES workouts(id) ON DELETE CASCADE, exercise_id INTEGER NOT NULL REFERENCES exercises(id) ON DELETE RESTRICT, reps INTEGER NOT NULL CHECK(reps > 0), weight REAL NOT NULL CHECK(weight >= 0));
'''

def db():
    if 'db' not in g:
        path = app.config['DATABASE']
        if path != ':memory:': Path(path).parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(path)
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys = ON')
        g.db.executescript(SCHEMA)
    return g.db

@app.teardown_appcontext
def close_db(error):
    conn = g.pop('db', None)
    if conn: conn.close()

def row(sql, args=()):
    result = db().execute(sql, args).fetchone()
    if result is None: abort(404)
    return result

def valid_date(value):
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False

def text_value(key, label, maximum=150, required=True):
    value = request.form.get(key, '').strip()
    if (required and not value) or len(value) > maximum:
        raise ValueError(f'Поле «{label}» должно содержать от 1 до {maximum} символов.' if required else f'Поле «{label}» слишком длинное.')
    return value

def save(sql, values, destination, **kwargs):
    db().execute(sql, values)
    db().commit()
    flash('Изменения сохранены.', 'success')
    return redirect(url_for(destination, **kwargs))

@app.route('/')
def index():
    return redirect(url_for('workouts'))

@app.route('/exercises', methods=['GET', 'POST'])
def exercises():
    if request.method == 'POST':
        try:
            vals = (text_value('name', 'Название'), text_value('muscle', 'Группа мышц'), text_value('description', 'Описание', 1000, False))
            return save('INSERT INTO exercises(name,muscle,description) VALUES(?,?,?)', vals, 'exercises')
        except ValueError as e: flash(str(e), 'error')
    q, muscle = request.args.get('q', '').strip(), request.args.get('muscle', '').strip()
    items = db().execute('SELECT * FROM exercises WHERE name LIKE ? AND (? = "" OR muscle = ?) ORDER BY name', ('%' + q + '%', muscle, muscle)).fetchall()
    groups = db().execute('SELECT DISTINCT muscle FROM exercises ORDER BY muscle').fetchall()
    return render_template('exercises.html', items=items, groups=groups, q=q, muscle=muscle)

@app.route('/exercises/<int:id>/edit', methods=['GET', 'POST'])
def exercise_edit(id):
    item = row('SELECT * FROM exercises WHERE id=?', (id,))
    if request.method == 'POST':
        try:
            vals = (text_value('name', 'Название'), text_value('muscle', 'Группа мышц'), text_value('description', 'Описание', 1000, False), id)
            return save('UPDATE exercises SET name=?,muscle=?,description=? WHERE id=?', vals, 'exercises')
        except ValueError as e: flash(str(e), 'error')
    return render_template('edit.html', kind='exercise', item=item)

@app.post('/exercises/<int:id>/delete')
def exercise_delete(id):
    row('SELECT id FROM exercises WHERE id=?', (id,))
    try: return save('DELETE FROM exercises WHERE id=?', (id,), 'exercises')
    except sqlite3.IntegrityError:
        flash('Упражнение используется в тренировках. Сначала удалите связанные подходы.', 'error')
        return redirect(url_for('exercises'))

@app.route('/workouts', methods=['GET', 'POST'])
def workouts():
    if request.method == 'POST':
        try:
            day = text_value('day', 'Дата', 10)
            if not valid_date(day): raise ValueError('Укажите корректную дату.')
            vals = (day, text_value('name', 'Название'), text_value('note', 'Заметка', 1000, False))
            return save('INSERT INTO workouts(day,name,note) VALUES(?,?,?)', vals, 'workouts')
        except ValueError as e: flash(str(e), 'error')
    start, end, exercise = (request.args.get(x, '').strip() for x in ('start', 'end', 'exercise'))
    if (start and not valid_date(start)) or (end and not valid_date(end)) or (start and end and start > end) or (exercise and not exercise.isdigit()):
        flash('Проверьте диапазон дат и упражнение.', 'error'); start, end, exercise = '', '', ''
    items = db().execute('''SELECT * FROM workouts w WHERE (?='' OR day>=?) AND (?='' OR day<=?) AND (?='' OR EXISTS (SELECT 1 FROM sets s WHERE s.workout_id=w.id AND s.exercise_id=?)) ORDER BY day DESC,id DESC''', (start,start,end,end,exercise,exercise)).fetchall()
    return render_template('workouts.html', items=items, exercises=db().execute('SELECT * FROM exercises ORDER BY name').fetchall(), start=start, end=end, selected=exercise, today=date.today().isoformat())

@app.route('/workouts/<int:id>/edit', methods=['GET', 'POST'])
def workout_edit(id):
    item = row('SELECT * FROM workouts WHERE id=?', (id,))
    if request.method == 'POST':
        try:
            day = text_value('day', 'Дата', 10)
            if not valid_date(day): raise ValueError('Укажите корректную дату.')
            vals = (day, text_value('name', 'Название'), text_value('note', 'Заметка', 1000, False), id)
            return save('UPDATE workouts SET day=?,name=?,note=? WHERE id=?', vals, 'workout', id=id)
        except ValueError as e: flash(str(e), 'error')
    return render_template('edit.html', kind='workout', item=item)

@app.post('/workouts/<int:id>/delete')
def workout_delete(id):
    row('SELECT id FROM workouts WHERE id=?', (id,))
    return save('DELETE FROM workouts WHERE id=?', (id,), 'workouts')

def set_values():
    import math
    try:
        exercise = int(request.form.get('exercise_id', ''))
        reps = int(request.form.get('reps', ''))
        weight = float(request.form.get('weight', '').replace(',', '.'))
        if reps < 1 or reps > 10000 or not math.isfinite(weight) or weight < 0 or weight > 10000: raise ValueError()
        if not db().execute('SELECT id FROM exercises WHERE id=?', (exercise,)).fetchone(): raise ValueError()
        return exercise, reps, weight
    except ValueError:
        raise ValueError('Выберите упражнение, укажите повторы от 1 до 10000 и вес от 0 до 10000 кг.')

@app.route('/workouts/<int:id>', methods=['GET', 'POST'])
def workout(id):
    item = row('SELECT * FROM workouts WHERE id=?', (id,))
    if request.method == 'POST':
        try:
            exercise, reps, weight = set_values()
            return save('INSERT INTO sets(workout_id,exercise_id,reps,weight) VALUES(?,?,?,?)', (id,exercise,reps,weight), 'workout', id=id)
        except ValueError as e: flash(str(e), 'error')
    sets = db().execute('SELECT s.*, e.name AS exercise FROM sets s JOIN exercises e ON e.id=s.exercise_id WHERE workout_id=? ORDER BY s.id', (id,)).fetchall()
    return render_template('workout.html', item=item, sets=sets, exercises=db().execute('SELECT * FROM exercises ORDER BY name').fetchall())

@app.route('/sets/<int:id>/edit', methods=['GET', 'POST'])
def set_edit(id):
    item = row('SELECT * FROM sets WHERE id=?', (id,))
    if request.method == 'POST':
        try:
            exercise, reps, weight = set_values()
            return save('UPDATE sets SET exercise_id=?,reps=?,weight=? WHERE id=?', (exercise,reps,weight,id), 'workout', id=item['workout_id'])
        except ValueError as e: flash(str(e), 'error')
    return render_template('edit.html', kind='set', item=item, exercises=db().execute('SELECT * FROM exercises ORDER BY name').fetchall())

@app.post('/sets/<int:id>/delete')
def set_delete(id):
    item = row('SELECT * FROM sets WHERE id=?', (id,))
    return save('DELETE FROM sets WHERE id=?', (id,), 'workout', id=item['workout_id'])

@app.get('/progress')
def progress():
    start, end, exercise = (request.args.get(x, '').strip() for x in ('start', 'end', 'exercise'))
    if (start and not valid_date(start)) or (end and not valid_date(end)) or (start and end and start > end) or (exercise and not exercise.isdigit()):
        flash('Проверьте диапазон дат и упражнение.', 'error'); start, end, exercise = '', '', ''
    count = db().execute('SELECT COUNT(*) FROM workouts WHERE (?="" OR day>=?) AND (?="" OR day<=?)', (start,start,end,end)).fetchone()[0]
    points = db().execute('''SELECT w.day, MAX(s.weight) AS weight FROM sets s JOIN workouts w ON w.id=s.workout_id WHERE s.exercise_id=? AND (?='' OR w.day>=?) AND (?='' OR w.day<=?) GROUP BY w.day ORDER BY w.day''', (exercise,start,start,end,end)).fetchall() if exercise else []
    return render_template('progress.html', exercises=db().execute('SELECT * FROM exercises ORDER BY name').fetchall(), selected=exercise, start=start, end=end, count=count, points=[dict(p) for p in points])

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=False)
