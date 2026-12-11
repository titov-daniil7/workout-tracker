import sqlite3
import pytest
from app import app

@pytest.fixture
def client(tmp_path):
    app.config.update(TESTING=True, DATABASE=str(tmp_path / 'test.sqlite3'), SECRET_KEY='test')
    return app.test_client()

def add_exercise(c):
    return c.post('/exercises', data={'name':'Присед', 'muscle':'Ноги', 'description':'Тест'})

def add_workout(c):
    return c.post('/workouts', data={'day':'2026-01-10', 'name':'День ног', 'note':''})

def test_exercise_create_edit_and_delete_restriction(client):
    add_exercise(client)
    client.post('/exercises/1/edit', data={'name':'Присед со штангой','muscle':'Ноги','description':''})
    assert 'Присед со штангой' in client.get('/exercises?q=штангой&muscle=Ноги').get_data(as_text=True)
    add_workout(client)
    client.post('/workouts/1', data={'exercise_id':'1','reps':'8','weight':'50'})
    assert 'используется' in client.post('/exercises/1/delete', follow_redirects=True).get_data(as_text=True)

def test_workout_set_edit_delete_history_and_progress(client):
    add_exercise(client); add_workout(client)
    client.post('/workouts/1', data={'exercise_id':'1','reps':'8','weight':'50'})
    client.post('/sets/1/edit', data={'exercise_id':'1','reps':'10','weight':'55'})
    assert '10 повторений' in client.get('/workouts/1').get_data(as_text=True)
    assert 'День ног' in client.get('/workouts?start=2026-01-01&end=2026-01-31&exercise=1').get_data(as_text=True)
    assert '55.0' in client.get('/progress?exercise=1').get_data(as_text=True)
    client.post('/sets/1/delete')
    assert 'Подходов пока нет' in client.get('/workouts/1').get_data(as_text=True)

def test_validation_and_persistence(client):
    assert 'Дата' in client.post('/workouts', data={'day':'2026-02-30','name':'Ошибка'}, follow_redirects=True).get_data(as_text=True) or 'дату' in client.post('/workouts', data={'day':'2026-02-30','name':'Ошибка'}, follow_redirects=True).get_data(as_text=True)
    add_exercise(client); add_workout(client)
    assert 'повторы' in client.post('/workouts/1', data={'exercise_id':'1','reps':'0','weight':'-1'}).get_data(as_text=True)
    with sqlite3.connect(app.config['DATABASE']) as conn:
        assert conn.execute('SELECT name FROM workouts').fetchone()[0] == 'День ног'
    assert 'День ног' in app.test_client().get('/workouts').get_data(as_text=True)

def test_workout_edit_and_cascade(client):
    add_exercise(client); add_workout(client)
    client.post('/workouts/1', data={'exercise_id':'1','reps':'5','weight':'0'})
    client.post('/workouts/1/edit', data={'day':'2026-01-11','name':'Новая','note':''})
    assert 'Новая' in client.get('/workouts/1').get_data(as_text=True)
    client.post('/workouts/1/delete')
    with sqlite3.connect(app.config['DATABASE']) as conn:
        assert conn.execute('SELECT COUNT(*) FROM sets').fetchone()[0] == 0
